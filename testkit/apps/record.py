import argparse
import base64
import gzip
import http.client
import json
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import time
import urllib.parse
import uuid
from contextlib import contextmanager
from pathlib import Path

POSTGRES_IMAGE = "tenax-oracle:18.6"
GITEA_IMAGE = "gitea/gitea@sha256:619803f3608fee9d3689e7747343f09ca341230a0c32122740802609b097fa3d"
DATABASE = "wire"
OWNER = "record-owner"
OTHER = "record-other"
REPO = "record-repo"
BRANCH = "record-branch"
FILE_PATH = "record.txt"
GITEA_CONFIG = "/data/gitea/conf/app.ini"
TESTKIT = Path(__file__).resolve().parents[2] / "testkit" / "out" / "testkit"
COMMAND_TIMEOUT = 60
START_TIMEOUT = 120


def _command(args, timeout=COMMAND_TIMEOUT, env=None):
    label = " ".join(args[:2]) if args[0] == "docker" else Path(args[0]).name
    environment = None if env is None else {**os.environ, **env}
    try:
        result = subprocess.run(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=timeout,
            check=False,
            env=environment,
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"{label} timed out") from None
    except OSError:
        raise RuntimeError(f"{label} could not start") from None
    if result.returncode != 0:
        raise RuntimeError(f"{label} failed with status {result.returncode}") from None
    return result


def _container_running(name):
    result = subprocess.run(
        ["docker", "inspect", "--format", "{{.State.Running}}", name],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=10,
        check=False,
    )
    if result.returncode != 0 and "no such" not in result.stderr.lower():
        raise RuntimeError(f"docker inspect failed with status {result.returncode}")
    return result.returncode == 0 and result.stdout.strip() == "true"


def _stop_container(name):
    if _container_running(name):
        _command(["docker", "stop", "--time", "10", name])


def _wait_postgres(name):
    deadline = time.monotonic() + START_TIMEOUT
    while time.monotonic() < deadline:
        if not _container_running(name):
            raise RuntimeError("PostgreSQL stopped before becoming ready")
        check = subprocess.run(
            [
                "docker",
                "exec",
                name,
                "pg_isready",
                "--host=127.0.0.1",
                "--username=postgres",
                "--dbname",
                DATABASE,
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=10,
            check=False,
        )
        if check.returncode == 0:
            return
        time.sleep(0.5)
    raise RuntimeError("PostgreSQL did not become ready")


def _free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _listens_on_loopback_only(port, tcp, tcp6):
    addresses = []
    for text in (tcp, tcp6):
        for line in text.splitlines():
            parts = line.split()
            if len(parts) < 4 or parts[3] != "0A":
                continue
            address, _, port_hex = parts[1].partition(":")
            if not port_hex:
                continue
            try:
                if int(port_hex, 16) == port:
                    addresses.append(address)
            except ValueError:
                continue
    return (
        "0100007F" in addresses
        and all(address == "0100007F" for address in addresses)
    )


def _require_loopback(application, port):
    try:
        tcp = Path("/proc/net/tcp").read_text()
        tcp6 = Path("/proc/net/tcp6").read_text()
    except OSError:
        raise RuntimeError(
            f"{application} listening addresses could not be read"
        ) from None
    if not _listens_on_loopback_only(port, tcp, tcp6):
        raise RuntimeError(
            f"{application} is not listening only on 127.0.0.1"
        )


def _wait_gitea(port, name):
    deadline = time.monotonic() + START_TIMEOUT
    while time.monotonic() < deadline:
        if not _container_running(name):
            raise RuntimeError("Gitea stopped before becoming ready")
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
        try:
            connection.request("GET", "/")
            response = connection.getresponse()
            response.read()
            if response.status < 500:
                return
        except (http.client.HTTPException, OSError):
            pass
        finally:
            connection.close()
        time.sleep(0.5)
    raise RuntimeError("Gitea did not become ready")


@contextmanager
def postgres_server(password):
    name = f"tenax-apps-postgres-{uuid.uuid4().hex[:12]}"
    started = False
    try:
        _command([
            "docker", "run", "--pull", "never", "--rm", "--detach", "--name", name,
            "--env", f"POSTGRES_PASSWORD={password}",
            "--env", "POSTGRES_USER=postgres",
            "--env", f"POSTGRES_DB={DATABASE}",
            "--env", "POSTGRES_INITDB_ARGS=--no-locale --encoding=UTF8",
            "--publish", "127.0.0.1::5432",
            POSTGRES_IMAGE,
            "-c", "ssl=off",
        ])
        started = True
        _wait_postgres(name)
        mapping = _command(["docker", "port", name, "5432/tcp"]).stdout.strip()
        host, port = mapping.splitlines()[0].rsplit(":", 1)
        if host != "127.0.0.1":
            raise RuntimeError("PostgreSQL is not bound to loopback")
        yield int(port)
    finally:
        if started:
            _stop_container(name)


@contextmanager
def gitea_server(proxy_port, database_password):
    name = f"tenax-apps-gitea-{uuid.uuid4().hex[:12]}"
    port = _free_port()
    started = False
    try:
        settings = {
            "GITEA__database__DB_TYPE": "postgres",
            "GITEA__database__HOST": f"127.0.0.1:{proxy_port}",
            "GITEA__database__NAME": DATABASE,
            "GITEA__database__USER": "postgres",
            "GITEA__database__PASSWD": database_password,
            "GITEA__database__SSL_MODE": "disable",
            "GITEA__security__INSTALL_LOCK": "true",
            "GITEA__server__DISABLE_SSH": "true",
            "GITEA__server__START_SSH_SERVER": "false",
            "GITEA__server__HTTP_ADDR": "127.0.0.1",
            "GITEA__server__HTTP_PORT": str(port),
            "GITEA__server__DOMAIN": "127.0.0.1",
            "GITEA__server__ROOT_URL": f"http://127.0.0.1:{port}/",
            "GITEA__server__OFFLINE_MODE": "true",
            "GITEA__service__DISABLE_REGISTRATION": "true",
        }
        env = [
            item
            for key, value in settings.items()
            for item in ("--env", f"{key}={value}")
        ]
        _command([
            "docker", "run", "--rm", "--detach", "--network", "host",
            "--workdir", "/etc/s6/gitea", "--name", name,
            *env, GITEA_IMAGE, "/etc/s6/gitea/run",
        ])
        started = True
        _wait_gitea(port, name)

        def restart():
            _command(["docker", "restart", "--time", "10", name])
            _wait_gitea(port, name)

        yield f"http://127.0.0.1:{port}", name, restart
    finally:
        if started:
            _stop_container(name)


def create_gitea_user(container_name, username, password):
    _command([
        "docker", "exec", "-u", "git", container_name,
        "gitea", "admin", "user", "create",
        "--config", GITEA_CONFIG,
        "--username", username,
        "--password", password,
        "--email", f"{username}@example.invalid",
        "--must-change-password=false",
    ])


def _wait_proxy_port(ready_path, process):
    deadline = time.monotonic() + START_TIMEOUT
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(
                f"capture-app proxy exited with status {process.returncode}"
            )
        try:
            text = Path(ready_path).read_text().strip()
            if text:
                port = int(text.splitlines()[0])
                if 1 <= port <= 65535:
                    return port
        except (OSError, ValueError):
            pass
        time.sleep(0.1)
    raise RuntimeError("capture-app proxy did not become ready")


@contextmanager
def capture_proxy(upstream_port, stop_path, wire_path):
    stop_path, wire_path = Path(stop_path), Path(wire_path)
    ready_path = wire_path.with_name(wire_path.name + ".ready")
    command = [
        str(TESTKIT), "capture-app",
        "--upstream", str(upstream_port),
        "--ready", str(ready_path),
        "--stop", str(stop_path),
        "--out", str(wire_path),
    ]
    try:
        process = subprocess.Popen(command)
    except OSError:
        raise RuntimeError("capture-app could not start") from None
    failed = True
    try:
        proxy_port = _wait_proxy_port(ready_path, process)
        failed = False
        try:
            yield proxy_port
        except BaseException:
            failed = True
            raise
    finally:
        stop_path.touch(exist_ok=True)
        if failed:
            if process.poll() is None:
                process.kill()
                process.wait()
        else:
            try:
                code = process.wait(timeout=COMMAND_TIMEOUT)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
                raise RuntimeError("capture-app did not stop") from None
            if code != 0:
                raise RuntimeError(f"capture-app failed with status {code}") from None
            if not wire_path.exists():
                raise RuntimeError("capture-app wrote no wire file") from None


def _raw_request(method, url, *, body=None, headers=None,
                 username=None, password=None):
    parts = urllib.parse.urlsplit(url)
    request_headers = {"Accept": "text/html,application/json"}
    if headers:
        request_headers.update(headers)
    if username is not None:
        token = base64.b64encode(
            f"{username}:{password}".encode("utf-8")
        ).decode("ascii")
        request_headers["Authorization"] = f"Basic {token}"
    connection = http.client.HTTPConnection(
        parts.hostname, parts.port or 80, timeout=30
    )
    target = parts.path or "/"
    if parts.query:
        target += "?" + parts.query
    try:
        connection.request(method, target, body=body, headers=request_headers)
        response = connection.getresponse()
        raw = response.read()
        status = response.status
        response_headers = response.getheaders()
    except (http.client.HTTPException, OSError):
        raise RuntimeError(
            f"HTTP request failed: {method} {parts.path}"
        ) from None
    finally:
        connection.close()
    return status, response_headers, raw


def http_request(method, url, *, body=None, headers=None, username=None, password=None):
    parts = urllib.parse.urlsplit(url)
    request_headers = {"Accept": "application/json"}
    if headers:
        request_headers.update(headers)
    if body is not None and "Content-Type" not in request_headers:
        request_headers["Content-Type"] = "application/json"
    if username is not None:
        token = base64.b64encode(
            f"{username}:{password}".encode("utf-8")
        ).decode("ascii")
        request_headers["Authorization"] = f"Basic {token}"
    connection = http.client.HTTPConnection(parts.hostname, parts.port or 80, timeout=30)
    target = parts.path or "/"
    if parts.query:
        target += "?" + parts.query
    try:
        connection.request(method, target, body=body, headers=request_headers)
        response = connection.getresponse()
        raw = response.read()
        status = response.status
    except (http.client.HTTPException, OSError):
        raise RuntimeError(f"HTTP request failed: {method} {url}") from None
    finally:
        connection.close()
    if not 200 <= status < 300:
        raise RuntimeError(f"HTTP request failed: {method} {url} -> HTTP {status}")
    if not raw:
        return {}
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise RuntimeError("HTTP request returned invalid JSON") from None


def exercise_gitea(base_url, request, *, owner, other, password, repo=REPO, branch=BRANCH, path=FILE_PATH):
    api = f"{base_url.rstrip('/')}/api/v1"
    repo_api = f"{api}/repos/{owner}/{repo}"

    def call(method, url, payload=None, username=owner):
        body, headers = None, {}
        if payload is not None:
            body = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        return request(
            method,
            url,
            body=body,
            headers=headers,
            username=username,
            password=password,
        )

    call("POST", f"{api}/user/repos", {
        "name": repo,
        "auto_init": True,
        "default_branch": "main",
        "private": False,
    })
    call("PUT", f"{repo_api}/collaborators/{other}", {"permission": "write"})
    call("POST", f"{repo_api}/branches", {
        "new_branch_name": branch,
        "old_branch_name": "main",
    })
    content = base64.b64encode(b"record file\nsecond line\n").decode("ascii")
    call("POST", f"{repo_api}/contents/{path}", {
        "content": content,
        "message": "Add record file",
        "branch": branch,
    })
    issue = call("POST", f"{repo_api}/issues", {
        "title": "Record issue",
        "body": "Record issue body",
    })
    call("POST", f"{repo_api}/issues/{issue['number']}/comments", {
        "body": "Record comment",
    })
    pull = call("POST", f"{repo_api}/pulls", {
        "head": branch,
        "base": "main",
        "title": "Record pull",
        "body": "Record pull body",
    })
    call("POST", f"{repo_api}/pulls/{pull['number']}/reviews", {
        "event": "COMMENT",
        "body": "Record review",
        "comments": [
            {
                "path": path,
                "body": "Record line review",
                "new_position": 1,
            },
        ],
    }, username=other)
    call("GET", f"{api}/repos/search?{urllib.parse.urlencode({'q': repo})}")
    call("GET", f"{api}/repos/issues/search?{urllib.parse.urlencode({'q': 'Record issue'})}")
    call("PUT", f"{api}/user/blocks/{other}")
    call("DELETE", f"{api}/user/blocks/{other}")
    return {"issue": issue["number"], "pull": pull["number"]}


def _verify_gitea(base_url, request, *, owner, password, repo, branch, path, created):
    api = f"{base_url.rstrip('/')}/api/v1"
    repo_api = f"{api}/repos/{owner}/{repo}"
    checks = [
        (repo_api, "full_name", "repository"),
        (f"{repo_api}/issues/{created.get('issue')}", "number", "issue"),
        (f"{repo_api}/pulls/{created.get('pull')}", "number", "pull request"),
        (f"{repo_api}/branches/{branch}", "name", "branch"),
        (
            f"{repo_api}/contents/{path}?{urllib.parse.urlencode({'ref': branch})}",
            "sha",
            "file",
        ),
    ]
    for url, field, what in checks:
        data = request(
            "GET",
            url,
            body=None,
            headers={},
            username=owner,
            password=password,
        )
        if not data.get(field):
            raise RuntimeError(f"{what} did not survive Gitea restart")


def _save_recording(out_path, wire_path, work_dir):
    wire = Path(wire_path).read_bytes()
    for value in (socket.gethostname(), str(Path.home())):
        encoded = value.encode("utf-8")
        if value and (encoded in wire or encoded.hex().encode("utf-8") in wire):
            raise RuntimeError(
                "Recording contains the host name or home directory of this computer"
            )
    target = Path(work_dir) / "output.wire.gz"
    target.write_bytes(gzip.compress(wire, mtime=0))
    os.replace(target, out_path)


def record_gitea(out_path, *, request=None, exercise=None):
    request = request or http_request
    exercise = exercise or exercise_gitea
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="tenax-apps-", dir=out_path.parent) as temp:
        work_dir = Path(temp)
        database_password = secrets.token_hex(16)
        user_password = "Rec-" + secrets.token_hex(16)
        stop_path, wire_path = work_dir / "capture.stop", work_dir / "capture.wire"
        with postgres_server(database_password) as postgres_port:
            with capture_proxy(postgres_port, stop_path, wire_path) as proxy_port:
                with gitea_server(proxy_port, database_password) as (api_url, gitea_name, restart):
                    create_gitea_user(gitea_name, OWNER, user_password)
                    create_gitea_user(gitea_name, OTHER, user_password)
                    created = exercise(
                        api_url,
                        request,
                        owner=OWNER,
                        other=OTHER,
                        password=user_password,
                    )
                    restart()
                    _verify_gitea(
                        api_url,
                        request,
                        owner=OWNER,
                        password=user_password,
                        repo=REPO,
                        branch=BRANCH,
                        path=FILE_PATH,
                        created=created,
                    )
        _save_recording(out_path, wire_path, work_dir)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="record.py")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("gitea").add_argument("--out", required=True)
    commands.add_parser("keycloak").add_argument("--out", required=True)
    commands.add_parser("temporal").add_argument("--out", required=True)
    commands.add_parser("redmine").add_argument("--out", required=True)
    commands.add_parser("nextcloud").add_argument("--out", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "gitea":
            record_gitea(args.out)
        elif args.command == "keycloak":
            import keycloak

            keycloak.record_keycloak(args.out)
        elif args.command == "temporal":
            import temporal

            temporal.record_temporal(args.out)
        elif args.command == "redmine":
            import redmine

            redmine.record_redmine(args.out)
        elif args.command == "nextcloud":
            import nextcloud

            nextcloud.record_nextcloud(args.out)
        return 0
    except Exception as error:
        sys.stderr.write(f"{error}\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
