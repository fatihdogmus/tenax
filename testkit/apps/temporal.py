import json
import os
import secrets
import socket
import tempfile
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

import record
from record import capture_proxy, postgres_server

TEMPORAL_SERVER_IMAGE = "temporalio/server@sha256:186e82429c2c22489a82cd1ef38f22b101d3b9e06a4e1d88b662061587182518"
TEMPORAL_TOOLS_IMAGE = "temporalio/admin-tools@sha256:6a92ffde3fd4d949204e3216b0c749bcc536b2902ec808ea665059762fcca27f"
TEMPORAL_HOSTNAME = "record-temporal"
TEMPORAL_TIMEOUT = 240
NAMESPACE = "record"
TASK_QUEUE = "record"
WORKER_IDENTITY = "record-worker"
CLUSTER_NAME = "active"
CORE_SCHEMA_DIR = "/etc/temporal/schema/postgresql/v12/temporal/versioned"
VISIBILITY_SCHEMA_DIR = "/etc/temporal/schema/postgresql/v12/visibility/versioned"
SDK_INSTALL = (
    "python3 -m pip install --require-hashes --only-binary :all: "
    "--requirement testkit/apps/temporal-requirements.txt"
)


def temporal_server_command(name, config_dir, uid, gid):
    config_path = str(Path(config_dir).resolve())
    return [
        "docker", "run", "--rm", "--detach",
        "--network", "host",
        "--name", name,
        "--hostname", TEMPORAL_HOSTNAME,
        "--user", f"{uid}:{gid}",
        "--volume", f"{config_path}:/cfg:ro",
        "--entrypoint", "temporal-server",
        TEMPORAL_SERVER_IMAGE,
        "--root", "/",
        "--config", "cfg",
        "--env", "server",
        "--allow-no-auth",
        "start",
    ]


def temporal_config(proxy_port, visibility_port, ports, core_password, visibility_password):
    frontend_grpc, frontend_membership, matching_grpc, matching_membership, \
        history_grpc, history_membership, worker_grpc, worker_membership = ports
    frontend_address = f"127.0.0.1:{frontend_grpc}"
    return {
        "log": {"stdout": True, "level": "warn"},
        "persistence": {
            "defaultStore": "core",
            "visibilityStore": "visibility",
            "numHistoryShards": 1,
            "datastores": {
                "core": {
                    "sql": {
                        "pluginName": "postgres12",
                        "databaseName": record.DATABASE,
                        "connectAddr": f"127.0.0.1:{proxy_port}",
                        "connectProtocol": "tcp",
                        "user": "postgres",
                        "password": core_password,
                        "maxConns": 10,
                        "maxIdleConns": 10,
                        "maxConnLifetime": "1h",
                    }
                },
                "visibility": {
                    "sql": {
                        "pluginName": "postgres12",
                        "databaseName": record.DATABASE,
                        "connectAddr": f"127.0.0.1:{visibility_port}",
                        "connectProtocol": "tcp",
                        "user": "postgres",
                        "password": visibility_password,
                        "maxConns": 5,
                        "maxIdleConns": 5,
                        "maxConnLifetime": "1h",
                    }
                },
            },
        },
        "global": {
            "membership": {
                "maxJoinDuration": "30s",
                "broadcastAddress": "127.0.0.1",
            }
        },
        "services": {
            "frontend": {
                "rpc": {
                    "grpcPort": frontend_grpc,
                    "membershipPort": frontend_membership,
                    "bindOnIP": "127.0.0.1",
                }
            },
            "matching": {
                "rpc": {
                    "grpcPort": matching_grpc,
                    "membershipPort": matching_membership,
                    "bindOnIP": "127.0.0.1",
                }
            },
            "history": {
                "rpc": {
                    "grpcPort": history_grpc,
                    "membershipPort": history_membership,
                    "bindOnIP": "127.0.0.1",
                }
            },
            "worker": {
                "rpc": {
                    "grpcPort": worker_grpc,
                    "membershipPort": worker_membership,
                    "bindOnIP": "127.0.0.1",
                }
            },
        },
        "clusterMetadata": {
            "enableGlobalNamespace": False,
            "failoverVersionIncrement": 10,
            "masterClusterName": CLUSTER_NAME,
            "currentClusterName": CLUSTER_NAME,
            "clusterInformation": {
                CLUSTER_NAME: {
                    "enabled": True,
                    "initialFailoverVersion": 1,
                    "rpcName": "frontend",
                    "rpcAddress": frontend_address,
                }
            },
        },
        "dcRedirectionPolicy": {"policy": "noop"},
        "archival": {
            "history": {"state": "disabled"},
            "visibility": {"state": "disabled"},
        },
        "publicClient": {"hostPort": frontend_address},
    }


def temporal_ports():
    sockets = []
    ports = []
    candidate = 1024 + secrets.randbelow(32768 - 1024)
    try:
        while len(ports) < 8:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            try:
                sock.bind(("127.0.0.1", candidate))
            except OSError:
                sock.close()
            else:
                sockets.append(sock)
                ports.append(candidate)
            candidate += 1
            if candidate >= 32768:
                candidate = 1024
        return ports
    finally:
        for sock in sockets:
            sock.close()


def _schema_command(port, password, database, tail):
    return [
        "docker", "run", "--rm", "--network", "host",
        "--entrypoint", "temporal-sql-tool",
        TEMPORAL_TOOLS_IMAGE,
        "--plugin", "postgres12",
        "--endpoint", "127.0.0.1",
        "--port", str(port),
        "--user", "postgres",
        "--password", password,
        "--database", database,
        *tail,
    ]


def temporal_schema_commands(proxy_port, visibility_port, core_password, visibility_password):
    return [
        _schema_command(
            proxy_port, core_password, record.DATABASE,
            ["setup-schema", "--version", "0.0"],
        ),
        _schema_command(
            proxy_port, core_password, record.DATABASE,
            ["update-schema", "--schema-dir", CORE_SCHEMA_DIR],
        ),
        _schema_command(
            visibility_port, visibility_password, record.DATABASE,
            ["setup-schema", "--version", "0.0"],
        ),
        _schema_command(
            visibility_port, visibility_password, record.DATABASE,
            ["update-schema", "--schema-dir", VISIBILITY_SCHEMA_DIR],
        ),
    ]


def _accepts_connection(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=2):
            return True
    except OSError:
        return False


def _wait_temporal(port, name, healthy):
    deadline = time.monotonic() + TEMPORAL_TIMEOUT
    address = f"127.0.0.1:{port}"
    while time.monotonic() < deadline:
        if not record._container_running(name):
            raise RuntimeError("Temporal stopped before becoming ready")
        if _accepts_connection(port) and healthy(address):
            return
        time.sleep(0.5)
    raise RuntimeError("Temporal did not become ready")


@contextmanager
def temporal_server(config_dir, port, healthy):
    name = f"tenax-apps-temporal-{uuid.uuid4().hex[:12]}"
    started = False
    try:
        record._command(
            temporal_server_command(name, config_dir, os.getuid(), os.getgid()),
            timeout=record.START_TIMEOUT,
        )
        started = True
        _wait_temporal(port, name, healthy)

        def restart():
            record._command(
                ["docker", "restart", "--time", "10", name],
                timeout=record.START_TIMEOUT,
            )
            _wait_temporal(port, name, healthy)

        yield f"127.0.0.1:{port}", name, restart
    finally:
        if started:
            record._stop_container(name)


def _load_workflows():
    try:
        import temporal_workflows
    except ModuleNotFoundError:
        raise RuntimeError(f"Temporal SDK is missing; install it with {SDK_INSTALL}") from None
    return temporal_workflows


def record_temporal(out_path, *, workflows=None):
    workflows = workflows or _load_workflows()
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="tenax-apps-", dir=out_path.parent) as temp:
        work_dir = Path(temp)
        core_password = secrets.token_hex(16)
        visibility_password = secrets.token_hex(16)
        ports = temporal_ports()
        frontend_port = ports[0]
        config_dir = work_dir / "config"
        config_dir.mkdir()
        stop_path = work_dir / "capture.stop"
        wire_path = work_dir / "capture.wire"
        with postgres_server(core_password) as core_port:
            with postgres_server(visibility_password) as visibility_port:
                with capture_proxy(core_port, stop_path, wire_path) as proxy_port:
                    config = temporal_config(
                        proxy_port,
                        visibility_port,
                        ports,
                        core_password,
                        visibility_password,
                    )
                    (config_dir / "server.yaml").write_text(json.dumps(config))
                    for command in temporal_schema_commands(
                        proxy_port,
                        visibility_port,
                        core_password,
                        visibility_password,
                    ):
                        record._command(command, timeout=record.START_TIMEOUT)
                    with temporal_server(
                        config_dir, frontend_port, workflows.check_health
                    ) as (address, _, restart):
                        workflows.run_workload(address, restart)
        record._save_recording(out_path, wire_path, work_dir)
