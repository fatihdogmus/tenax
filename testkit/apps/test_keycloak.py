import gzip
import json
import socket
import sys
import tempfile
import unittest
import urllib.parse
from contextlib import contextmanager
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import keycloak
import record
KEYCLOAK_IMAGE = "quay.io/keycloak/keycloak@sha256:8671e6d0c04be1cbad611282a4f01180c548af08a2b028686b00245e90c24406"
FAKE_ADMIN_PASSWORD = "fake-admin-password"
FAKE_USER_PASSWORD = "fake-user-password"
form = urllib.parse.parse_qs

def env_map(args):
    pairs = [args[i + 1].split("=", 1) for i, item in enumerate(args[:-1]) if item in ("--env", "-e")]
    return {key: value for key, value in pairs}

def assert_jdbc_url(case, url, port):
    case.assertTrue(url.startswith("jdbc:postgresql://"))
    parts = urllib.parse.urlsplit(url[len("jdbc:"):])
    query = form(parts.query)
    case.assertEqual((parts.hostname, parts.port, parts.path), ("127.0.0.1", port, f"/{record.DATABASE}"))
    case.assertEqual((query.get("sslmode"), query.get("gssEncMode")), (["disable"], ["disable"]))

@contextmanager
def recording_gzip(events):
    original = gzip.compress
    def compress(data, *args, **kwargs):
        events.append("gzip")
        return original(data, *args, **kwargs)
    with mock.patch.object(gzip, "compress", side_effect=compress):
        yield

@contextmanager
def patched_services():
    events, ports = [], [15432]
    @contextmanager
    def lifecycle(name, value):
        events.append(f"{name}-enter")
        try:
            yield value
        finally:
            events.append(f"{name}-exit")
    def postgres(password):
        port = ports.pop(0)
        return lifecycle(f"postgres{port}", port)
    @contextmanager
    def capture(upstream_port, stop_path, wire_path):
        events.append(f"capture:{upstream_port}")
        try:
            yield 25432
        finally:
            events.append("capture-exit")
            Path(wire_path).write_bytes(b"wire-bytes\n")
    @contextmanager
    def server(proxy_port, *args, **kwargs):
        events.append(f"keycloak:{proxy_port}")
        def restart():
            events.append("restart")
        try:
            yield "http://127.0.0.1:18080", "kc-test", restart
        finally:
            events.append("keycloak-exit")
    def verify(*args, **kwargs):
        events.append("verify")
    mocks = {
        "postgres_server": mock.Mock(side_effect=postgres),
        "capture_proxy": mock.Mock(side_effect=capture),
        "keycloak_server": mock.Mock(side_effect=server),
        "_verify_keycloak": mock.Mock(side_effect=verify),
    }
    with mock.patch.multiple(keycloak, **mocks):
        yield events

def exercise_recording(events, error=None):
    def exercise(*args, **kwargs):
        events.append("exercise")
        if error:
            raise error
    return exercise

class RecordingLifecycleTests(unittest.TestCase):
    def test_lifecycle_success_and_failure(self):
        expected = [
            "postgres15432-enter", "capture:15432", "keycloak:25432", "exercise",
            "restart", "verify", "keycloak-exit", "capture-exit",
            "postgres15432-exit", "gzip",
        ]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out.wire.gz"
            with patched_services() as events, recording_gzip(events):
                keycloak.record_keycloak(out, request=mock.Mock(), exercise=exercise_recording(events))
            self.assertEqual(events, expected)
            data = out.read_bytes()
            self.assertEqual((data[:2], int.from_bytes(data[4:8], "little")), (b"\x1f\x8b", 0))
            self.assertEqual(gzip.decompress(data), b"wire-bytes\n")
            self.assertEqual([path.name for path in Path(tmp).iterdir()], ["out.wire.gz"])
            out.unlink()
            out.write_bytes(b"existing")
            with patched_services() as events, recording_gzip(events):
                with self.assertRaises(RuntimeError):
                    keycloak.record_keycloak(
                        out, request=mock.Mock(),
                        exercise=exercise_recording(events, RuntimeError("boom")),
                    )
            self.assertEqual(out.read_bytes(), b"existing")
            self.assertEqual([path.name for path in Path(tmp).iterdir()], ["out.wire.gz"])
            self.assertNotIn("gzip", events)
            self.assertEqual(events[-3:], ["keycloak-exit", "capture-exit", "postgres15432-exit"])

class KeycloakCommandTests(unittest.TestCase):
    def test_server_arguments(self):
        args = keycloak.keycloak_server_command("kc", 25432, "db-secret", 18080, "admin-secret")
        self.assertIn(KEYCLOAK_IMAGE, args)
        self.assertIn("start-dev", args)
        envs = env_map(args)
        assert_jdbc_url(self, envs["KC_DB_URL"], 25432)
        self.assertEqual(envs.get("KC_DB_PASSWORD"), "db-secret")
        for flag in [
            "--cache=local", "--http-enabled=true", "--http-host=127.0.0.1",
            "--http-port=18080", "--hostname-strict=false",
        ]:
            self.assertIn(flag, args)
        self.assertNotIn("KC_HOSTNAME", envs)
        self.assertFalse(any(arg.startswith("--hostname=") for arg in args))
        self.assertNotIn(socket.gethostname(), " ".join(args))
        self.assertFalse(any("migration" in arg.lower() or "initialize-empty" in arg.lower() for arg in args))
        self.assertFalse(any("MIGRATION" in key or "INITIALIZE_EMPTY" in key for key in envs))

class RecordContainerRunningTests(unittest.TestCase):
    def test_no_such_object_is_false_but_permission_denied_raises(self):
        for message in [
            "error: no such object: tenax-apps-missing\n",
            "Error: No such object: tenax-apps-missing\n",
        ]:
            result = mock.Mock(returncode=1, stdout="", stderr=message)
            with mock.patch.object(record.subprocess, "run", return_value=result):
                self.assertFalse(record._container_running("tenax-apps-missing"))
        denied = mock.Mock(returncode=1, stdout="", stderr="permission denied\n")
        with mock.patch.object(record.subprocess, "run", return_value=denied):
            with self.assertRaises(RuntimeError):
                record._container_running("tenax-apps-missing")

class FakeTransport:
    def __init__(self):
        r = keycloak.REALM
        a = f"/admin/realms/{r}"
        self.calls = []
        self.responses = {
            a: {"realm": r},
            f"{a}/users": [{"id": "user-id", "username": keycloak.USER}],
            f"{a}/groups": [{"id": "group-id", "name": keycloak.GROUP}],
            f"{a}/roles": [{"id": "role-id", "name": keycloak.ROLE}],
            f"{a}/roles/{keycloak.ROLE}": {"id": "role-id", "name": keycloak.ROLE},
            f"{a}/clients": [{"id": "client-id", "clientId": keycloak.CLIENT}],
            f"{a}/organizations": [{"id": "org-id", "name": keycloak.ORGANIZATION}],
            f"{a}/users/user-id/groups": [{"id": "group-id", "name": keycloak.GROUP}],
            f"{a}/users/user-id/role-mappings/realm": [{"id": "role-id", "name": keycloak.ROLE}],
            f"{a}/organizations/org-id/members": [{"id": "user-id"}],
        }
    def __call__(self, method, url, *, body=None, headers=None, username=None, password=None):
        r = keycloak.REALM
        path = urllib.parse.urlsplit(url).path
        text = body.decode() if isinstance(body, bytes) else body
        self.calls.append((method, path, text, headers or {}))
        if path == "/realms/master/protocol/openid-connect/token":
            return {"access_token": "admin-token"}
        if path == f"/realms/{r}/protocol/openid-connect/token":
            if form(text or "").get("grant_type") == ["refresh_token"]:
                return {"access_token": "access-2", "refresh_token": "refresh-2"}
            return {"access_token": "access-1", "refresh_token": "refresh-1"}
        if path == f"/realms/{r}/protocol/openid-connect/logout":
            return {}
        if method == "GET":
            return self.responses[path]
        return {}

class KeycloakApiTests(unittest.TestCase):
    def test_exercise_verify_login_refresh_logout_group_role_org(self):
        r = keycloak.REALM
        a = f"/admin/realms/{r}"
        base = "http://127.0.0.1:18080"
        transport = FakeTransport()
        keycloak.exercise_keycloak(
            base, transport, admin_password=FAKE_ADMIN_PASSWORD, password=FAKE_USER_PASSWORD
        )
        self.assertEqual(
            [(m, p) for m, p, _, _ in transport.calls if p.startswith("/admin/") and m != "GET"],
            [
                ("POST", "/admin/realms"), ("POST", f"{a}/users"), ("POST", f"{a}/groups"),
                ("PUT", f"{a}/users/user-id/groups/group-id"), ("POST", f"{a}/roles"),
                ("POST", f"{a}/users/user-id/role-mappings/realm"), ("POST", f"{a}/clients"),
                ("POST", f"{a}/organizations"), ("POST", f"{a}/organizations/org-id/members"),
            ],
        )
        before = len(transport.calls)
        keycloak._verify_keycloak(
            base, transport, admin_password=FAKE_ADMIN_PASSWORD, password=FAKE_USER_PASSWORD
        )
        verify = [(m, p) for m, p, _, _ in transport.calls[before:]]
        for required in [
            ("POST", "/realms/master/protocol/openid-connect/token"), ("GET", a),
            ("GET", f"{a}/users/user-id/groups"), ("GET", f"{a}/users/user-id/role-mappings/realm"),
            ("GET", f"{a}/clients"), ("GET", f"{a}/organizations/org-id/members"),
        ]:
            self.assertIn(required, verify)
        calls = transport.calls
        admin = form(calls[0][2])
        self.assertEqual(calls[0][1], "/realms/master/protocol/openid-connect/token")
        self.assertEqual(
            (admin["client_id"], admin["grant_type"], admin["password"]),
            (["admin-cli"], ["password"], [FAKE_ADMIN_PASSWORD]),
        )
        self.assertEqual(calls[0][3].get("Content-Type"), "application/x-www-form-urlencoded")
        for _, path, _, headers in calls:
            if path.startswith("/admin/"):
                self.assertEqual(headers.get("Authorization"), "Bearer admin-token")
        def body(method, path):
            return next(text for m, p, text, _ in calls if (m, p) == (method, path))
        realm_body = json.loads(body("POST", "/admin/realms"))
        self.assertIs(realm_body.get("organizationsEnabled"), True)
        user_body = json.loads(body("POST", f"{a}/users"))
        self.assertEqual(user_body["credentials"][0]["value"], FAKE_USER_PASSWORD)
        self.assertIn(keycloak.ROLE, body("POST", f"{a}/users/user-id/role-mappings/realm"))
        self.assertIn("user-id", body("POST", f"{a}/organizations/org-id/members"))
        tokens = [text for m, p, text, _ in calls if p == f"/realms/{r}/protocol/openid-connect/token"]
        self.assertEqual(len(tokens), 3)
        login, refresh, verify_login = (form(text) for text in tokens)
        self.assertEqual(
            (login["grant_type"], login["client_id"], login["username"], login["password"]),
            (["password"], [keycloak.CLIENT], [keycloak.USER], [FAKE_USER_PASSWORD]),
        )
        self.assertEqual(
            (refresh["grant_type"], refresh["refresh_token"]),
            (["refresh_token"], ["refresh-1"]),
        )
        self.assertEqual(verify_login["password"], [FAKE_USER_PASSWORD])
        logouts = [
            form(text) for m, p, text, _ in calls
            if p == f"/realms/{r}/protocol/openid-connect/logout"
        ]
        self.assertEqual(len(logouts), 2)
        self.assertEqual(
            (logouts[0]["client_id"], logouts[0]["refresh_token"]),
            ([keycloak.CLIENT], ["refresh-2"]),
        )

    def test_missing_named_user_in_nonempty_lookup_fails(self):
        r = keycloak.REALM
        transport = FakeTransport()
        transport.responses[f"/admin/realms/{r}/users"] = [
            {"id": "other-id", "username": "other-user"}
        ]
        with self.assertRaises(RuntimeError):
            keycloak.exercise_keycloak(
                "http://127.0.0.1:18080",
                transport,
                admin_password=FAKE_ADMIN_PASSWORD,
                password=FAKE_USER_PASSWORD,
            )
        self.assertFalse(
            any("/users/other-id" in p for _, p, _, _ in transport.calls)
        )

if __name__ == "__main__":
    unittest.main()
