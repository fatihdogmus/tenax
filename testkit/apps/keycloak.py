import gzip
import http.client
import json
import os
import secrets
import tempfile
import time
import urllib.parse
import uuid
from contextlib import contextmanager
from pathlib import Path

import record
from record import capture_proxy, http_request, postgres_server

KEYCLOAK_IMAGE = "quay.io/keycloak/keycloak@sha256:8671e6d0c04be1cbad611282a4f01180c548af08a2b028686b00245e90c24406"
REALM = "record"
USER = "record-user"
GROUP = "record-group"
ROLE = "record-role"
CLIENT = "record-client"
ORGANIZATION = "record-organization"
ADMIN_USER = "admin"
USER_FIRST = "Record"
USER_LAST = "Keycloak"
KEYCLOAK_TIMEOUT = 240
FORM_HEADERS = {"Content-Type": "application/x-www-form-urlencoded"}


def keycloak_server_command(name, proxy_port, database_password, http_port, admin_password):
    database_url = (
        f"jdbc:postgresql://127.0.0.1:{proxy_port}/{record.DATABASE}"
        "?sslmode=disable&gssEncMode=disable"
    )
    return [
        "docker", "run", "--rm", "--detach", "--network", "host", "--name", name,
        "--env", "KC_DB=postgres",
        "--env", f"KC_DB_URL={database_url}",
        "--env", "KC_DB_USERNAME=postgres",
        "--env", f"KC_DB_PASSWORD={database_password}",
        "--env", f"KC_BOOTSTRAP_ADMIN_USERNAME={ADMIN_USER}",
        "--env", f"KC_BOOTSTRAP_ADMIN_PASSWORD={admin_password}",
        KEYCLOAK_IMAGE,
        "start-dev",
        "--cache=local",
        "--http-enabled=true",
        "--http-host=127.0.0.1",
        f"--http-port={http_port}",
        "--hostname-strict=false",
    ]


def _wait_keycloak(port, name):
    deadline = time.monotonic() + KEYCLOAK_TIMEOUT
    path = "/realms/master/.well-known/openid-configuration"
    while time.monotonic() < deadline:
        if not record._container_running(name):
            raise RuntimeError("Keycloak stopped before becoming ready")
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
        try:
            connection.request("GET", path)
            response = connection.getresponse()
            response.read()
            if response.status == 200:
                return
        except (http.client.HTTPException, OSError):
            pass
        finally:
            connection.close()
        time.sleep(0.5)
    raise RuntimeError("Keycloak did not become ready")


@contextmanager
def keycloak_server(proxy_port, database_password, admin_password):
    name = f"tenax-apps-keycloak-{uuid.uuid4().hex[:12]}"
    port = record._free_port()
    started = False
    try:
        record._command(
            keycloak_server_command(name, proxy_port, database_password, port, admin_password),
            timeout=record.START_TIMEOUT,
        )
        started = True
        _wait_keycloak(port, name)

        def restart():
            record._command(["docker", "restart", "--time", "10", name],
                            timeout=record.START_TIMEOUT)
            _wait_keycloak(port, name)

        yield f"http://127.0.0.1:{port}", name, restart
    finally:
        if started:
            record._stop_container(name)


def _oidc_session(base, request):
    def post(path, fields):
        return request(
            "POST", base + path,
            body=urllib.parse.urlencode(fields).encode("utf-8"),
            headers=FORM_HEADERS,
        )

    def token_call(path, fields):
        data = post(path, fields)
        if not isinstance(data, dict) or not data.get("access_token"):
            raise RuntimeError("Keycloak token call returned no access token")
        if not data.get("refresh_token"):
            raise RuntimeError("Keycloak token call returned no refresh token")
        return data["refresh_token"]

    def admin_login(password):
        data = post("/realms/master/protocol/openid-connect/token", {
            "grant_type": "password", "client_id": "admin-cli",
            "username": ADMIN_USER, "password": password,
        })
        if not isinstance(data, dict) or not data.get("access_token"):
            raise RuntimeError("Keycloak admin login returned no access token")
        return data["access_token"]

    def user_login(password):
        return token_call(f"/realms/{REALM}/protocol/openid-connect/token", {
            "grant_type": "password", "client_id": CLIENT,
            "username": USER, "password": password,
        })

    def refresh_token(token):
        return token_call(f"/realms/{REALM}/protocol/openid-connect/token", {
            "grant_type": "refresh_token", "client_id": CLIENT, "refresh_token": token,
        })

    def logout(token):
        post(f"/realms/{REALM}/protocol/openid-connect/logout",
             {"client_id": CLIENT, "refresh_token": token})

    return admin_login, user_login, refresh_token, logout


def _admin_session(base, request, token):
    headers = {"Authorization": f"Bearer {token}"}

    def call(method, path, payload=None):
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        return request(method, base + path, body=body, headers=headers)

    return call


def _lookup_list(admin, path, what, field, value):
    data = admin("GET", path)
    if not isinstance(data, list) or not data:
        raise RuntimeError(f"Keycloak {what} returned no results")
    for item in data:
        if isinstance(item, dict) and item.get(field) == value and item.get("id"):
            return item["id"]
    raise RuntimeError(f"Keycloak {what} did not match")


def _query(**params):
    return urllib.parse.urlencode(params)


def _lookup_user(admin):
    return _lookup_list(admin, f"/admin/realms/{REALM}/users?{_query(username=USER, exact='true')}",
                        "user lookup", "username", USER)


def _lookup_group(admin):
    return _lookup_list(admin, f"/admin/realms/{REALM}/groups?{_query(search=GROUP)}",
                        "group lookup", "name", GROUP)


def _lookup_role(admin):
    data = admin("GET", f"/admin/realms/{REALM}/roles/{ROLE}")
    if not isinstance(data, dict) or not data.get("id"):
        raise RuntimeError("Keycloak role lookup returned no id")
    return data["id"]


def _lookup_client(admin):
    return _lookup_list(admin, f"/admin/realms/{REALM}/clients?{_query(clientId=CLIENT)}",
                        "client lookup", "clientId", CLIENT)


def _lookup_organization(admin):
    return _lookup_list(admin, f"/admin/realms/{REALM}/organizations?{_query(search=ORGANIZATION)}",
                        "organization lookup", "name", ORGANIZATION)


def _require_item(data, what, field, value):
    if not isinstance(data, list) or not data:
        raise RuntimeError(f"Keycloak {what} returned no results")
    if not any(isinstance(item, dict) and item.get(field) == value for item in data):
        raise RuntimeError(f"Keycloak {what} did not survive restart")


def exercise_keycloak(base_url, request, *, admin_password, password):
    base = base_url.rstrip("/")
    admin_login, user_login, refresh_token, logout = _oidc_session(base, request)
    admin = _admin_session(base, request, admin_login(admin_password))
    admin("POST", "/admin/realms", {
        "realm": REALM, "enabled": True, "organizationsEnabled": True,
    })
    admin("POST", f"/admin/realms/{REALM}/users", {
        "username": USER, "enabled": True, "email": f"{USER}@example.invalid",
        "firstName": USER_FIRST, "lastName": USER_LAST, "emailVerified": True,
        "credentials": [{"type": "password", "value": password, "temporary": False}],
    })
    user_id = _lookup_user(admin)
    admin("POST", f"/admin/realms/{REALM}/groups", {"name": GROUP})
    group_id = _lookup_group(admin)
    admin("PUT", f"/admin/realms/{REALM}/users/{user_id}/groups/{group_id}")
    admin("POST", f"/admin/realms/{REALM}/roles", {"name": ROLE})
    role_id = _lookup_role(admin)
    admin("POST", f"/admin/realms/{REALM}/users/{user_id}/role-mappings/realm",
          [{"id": role_id, "name": ROLE}])
    admin("POST", f"/admin/realms/{REALM}/clients", {
        "clientId": CLIENT, "enabled": True, "publicClient": True,
        "directAccessGrantsEnabled": True, "standardFlowEnabled": True,
    })
    admin("POST", f"/admin/realms/{REALM}/organizations", {
        "name": ORGANIZATION, "alias": ORGANIZATION, "enabled": True,
    })
    organization_id = _lookup_organization(admin)
    admin("POST", f"/admin/realms/{REALM}/organizations/{organization_id}/members",
          user_id)
    logout(refresh_token(user_login(password)))


def _verify_keycloak(base_url, request, *, admin_password, password):
    base = base_url.rstrip("/")
    admin_login, user_login, _, logout = _oidc_session(base, request)
    admin = _admin_session(base, request, admin_login(admin_password))
    realm_data = admin("GET", f"/admin/realms/{REALM}")
    if not isinstance(realm_data, dict) or realm_data.get("realm") != REALM:
        raise RuntimeError("Keycloak realm did not survive restart")
    user_id = _lookup_user(admin)
    _lookup_group(admin)
    _lookup_role(admin)
    _lookup_client(admin)
    organization_id = _lookup_organization(admin)
    _require_item(admin("GET", f"/admin/realms/{REALM}/users/{user_id}/groups"),
                  "group membership", "name", GROUP)
    _require_item(
        admin("GET", f"/admin/realms/{REALM}/users/{user_id}/role-mappings/realm"),
        "role assignment", "name", ROLE,
    )
    _require_item(
        admin("GET", f"/admin/realms/{REALM}/organizations/{organization_id}/members"),
        "organization membership", "id", user_id,
    )
    logout(user_login(password))


def record_keycloak(out_path, *, request=None, exercise=None):
    request = request or http_request
    exercise = exercise or exercise_keycloak
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="tenax-apps-", dir=out_path.parent) as temp:
        work_dir = Path(temp)
        database_password = secrets.token_hex(16)
        admin_password = "Rec-" + secrets.token_hex(16)
        user_password = "Rec-" + secrets.token_hex(16)
        stop_path = work_dir / "capture.stop"
        wire_path = work_dir / "capture.wire"
        with postgres_server(database_password) as postgres_port:
            with capture_proxy(postgres_port, stop_path, wire_path) as proxy_port:
                with keycloak_server(
                    proxy_port, database_password, admin_password
                ) as (base_url, _, restart):
                    exercise(base_url, request, admin_password=admin_password,
                             password=user_password)
                    restart()
                    _verify_keycloak(base_url, request, admin_password=admin_password,
                                     password=user_password)
            wire = wire_path.read_bytes()
        target = work_dir / "output.wire.gz"
        target.write_bytes(gzip.compress(wire, mtime=0))
        os.replace(target, out_path)
