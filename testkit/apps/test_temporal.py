import gzip
import io
import json
import socket
import sys
import tempfile
import unittest
from contextlib import ExitStack, contextmanager, redirect_stderr
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import record
import temporal

SERVER_DIGEST = "temporalio/server@sha256:186e82429c2c22489a82cd1ef38f22b101d3b9e06a4e1d88b662061587182518"
TOOLS_DIGEST = "temporalio/admin-tools@sha256:6a92ffde3fd4d949204e3216b0c749bcc536b2902ec808ea665059762fcca27f"
PORTS = [26001, 26002, 26003, 26004, 26005, 26006, 26007, 26008]
CORE_SCHEMA_DIR = "/etc/temporal/schema/postgresql/v12/temporal/versioned"
VISIBILITY_SCHEMA_DIR = "/etc/temporal/schema/postgresql/v12/visibility/versioned"
INSTALL_COMMAND = (
    "python3 -m pip install --require-hashes --only-binary :all: "
    "--requirement testkit/apps/temporal-requirements.txt"
)


class TemporalCommandTests(unittest.TestCase):
    def test_server_command_uses_digest_fixed_host_and_caller_user(self):
        args = temporal.temporal_server_command("temporal-test", "/work/cfg", 1234, 5678)
        self.assertIn(SERVER_DIGEST, args)
        self.assertEqual(args[args.index("--user") + 1], "1234:5678")
        self.assertEqual(args[args.index("--hostname") + 1], temporal.TEMPORAL_HOSTNAME)
        self.assertEqual(args[args.index("--network") + 1], "host")
        self.assertEqual(args[args.index("--volume") + 1], "/work/cfg:/cfg:ro")
        self.assertEqual(args[args.index("--entrypoint") + 1], "temporal-server")
        self.assertEqual(
            args[args.index(SERVER_DIGEST) + 1:],
            ["--root", "/", "--config", "cfg", "--env", "server", "--allow-no-auth", "start"],
        )
        self.assertNotIn("--publish", args)
        self.assertFalse(any(arg.startswith("-p") for arg in args))
        joined = " ".join(args)
        self.assertNotIn("0.0.0.0", joined)
        self.assertNotIn(socket.gethostname(), joined)
        self.assertNotIn("password", joined.lower())
        self.assertNotIn("secret", joined.lower())

    def test_configuration_points_core_and_visibility_at_their_own_loopback_ports(self):
        config = temporal.temporal_config(25432, 15433, PORTS, "core-pw", "visibility-pw")
        persistence = config["persistence"]
        self.assertEqual(persistence["defaultStore"], "core")
        self.assertEqual(persistence["visibilityStore"], "visibility")
        core = persistence["datastores"]["core"]["sql"]
        visibility = persistence["datastores"]["visibility"]["sql"]
        self.assertEqual(core["connectAddr"], "127.0.0.1:25432")
        self.assertEqual(visibility["connectAddr"], "127.0.0.1:15433")
        self.assertEqual((core["databaseName"], visibility["databaseName"]), ("wire", "wire"))
        self.assertEqual((core["password"], visibility["password"]), ("core-pw", "visibility-pw"))
        self.assertEqual(persistence["numHistoryShards"], 1)
        self.assertEqual(config["log"]["level"], "warn")
        found_ports = []
        for service in config["services"].values():
            rpc = service["rpc"]
            self.assertEqual(rpc["bindOnIP"], "127.0.0.1")
            found_ports.extend([rpc["grpcPort"], rpc["membershipPort"]])
        self.assertEqual(found_ports, PORTS)
        self.assertEqual(len(set(found_ports)), 8)
        self.assertTrue(all(0 < port < 32768 for port in found_ports))
        self.assertEqual(config["global"]["membership"]["broadcastAddress"], "127.0.0.1")
        self.assertEqual(
            config["clusterMetadata"]["clusterInformation"]["active"]["rpcAddress"],
            "127.0.0.1:26001",
        )
        self.assertEqual(config["publicClient"]["hostPort"], "127.0.0.1:26001")
        for sql in (core, visibility):
            self.assertEqual(sql["connectProtocol"], "tcp")
            self.assertEqual(sql["user"], "postgres")
            self.assertTrue(sql["connectAddr"].startswith("127.0.0.1:"))

    def test_ports_are_eight_different_loopback_ports_below_the_smallint_limit(self):
        ports = temporal.temporal_ports()
        self.assertEqual(len(ports), 8)
        self.assertEqual(len(set(ports)), 8)
        for port in ports:
            self.assertTrue(0 < port < 32768, port)
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", port))

    def test_schema_runs_setup_then_update_for_core_through_proxy_then_visibility(self):
        commands = temporal.temporal_schema_commands(
            25432, 15433, "core-pw", "visibility-pw"
        )
        self.assertEqual(len(commands), 4)
        seen = []
        for args in commands:
            self.assertIn(TOOLS_DIGEST, args)
            self.assertEqual(args[args.index("--entrypoint") + 1], "temporal-sql-tool")
            self.assertEqual(args[args.index("--network") + 1], "host")
            self.assertEqual(args[args.index("--plugin") + 1], "postgres12")
            self.assertEqual(args[args.index("--endpoint") + 1], "127.0.0.1")
            self.assertEqual(args[args.index("--user") + 1], "postgres")
            self.assertNotIn("--quiet", args)
            database = args[args.index("--database") + 1]
            port = args[args.index("--port") + 1]
            password = args[args.index("--password") + 1]
            tail = args[args.index("--database") + 2:]
            seen.append((database, port, password, tuple(tail)))
        self.assertEqual(seen, [
            ("wire", "25432", "core-pw", ("setup-schema", "--version", "0.0")),
            ("wire", "25432", "core-pw", ("update-schema", "--schema-dir", CORE_SCHEMA_DIR)),
            (
                "wire", "15433", "visibility-pw",
                ("setup-schema", "--version", "0.0"),
            ),
            (
                "wire", "15433", "visibility-pw",
                ("update-schema", "--schema-dir", VISIBILITY_SCHEMA_DIR),
            ),
        ])


class TemporalReadyTests(unittest.TestCase):
    def test_wait_requires_connection_then_health(self):
        with mock.patch.object(temporal.record, "_container_running", return_value=True), \
                mock.patch.object(
                    temporal, "_accepts_connection", side_effect=[False, True]
                ) as accepts, \
                mock.patch.object(temporal.time, "sleep") as sleep:
            healthy = mock.Mock(return_value=True)
            temporal._wait_temporal(26001, "temporal-test", healthy)
        healthy.assert_called_once_with("127.0.0.1:26001")
        self.assertEqual(accepts.call_count, 2)
        sleep.assert_called_once_with(0.5)


@contextmanager
def patched_services(failure_after=None):
    events = []
    commands = []
    postgres_ports = iter([15432, 15433])
    configs = []

    @contextmanager
    def postgres(password):
        port = next(postgres_ports)
        database = record.DATABASE if port == 15432 else "visibility"
        events.append(f"postgres-enter:{database}")
        try:
            yield port
        finally:
            events.append(f"postgres-exit:{database}")

    @contextmanager
    def capture(upstream_port, stop_path, wire_path):
        events.append(f"capture-enter:{upstream_port}")
        try:
            yield 25432
        finally:
            events.append("capture-exit")
            Path(wire_path).write_bytes(b"wire-bytes\n")

    def command(args, timeout=None):
        commands.append(args)
        events.append("command:" + args[-1])
        if failure_after is not None and len(commands) > failure_after:
            raise RuntimeError("schema failed")
        return mock.Mock(stdout="")

    @contextmanager
    def server(config_dir, port, healthy):
        entries = sorted(path.name for path in Path(config_dir).iterdir())
        events.append(f"temporal-enter:{port}")
        for name in entries:
            events.append(f"config:{name}")
        configs.append(json.loads((Path(config_dir) / "server.yaml").read_text()))
        address = f"127.0.0.1:{port}"
        healthy(address)

        def restart():
            events.append("restart")
            healthy(address)

        try:
            yield address, "temporal-test", restart
        finally:
            events.append("temporal-exit")

    class Workflows:
        def check_health(self, address):
            events.append(f"health:{address}")
            return True

        def run_workload(self, address, restart):
            events.append(f"before:{address}")
            restart()
            events.append(f"after:{address}")

    schema = [["schema", str(at)] for at in range(1, 5)]
    with ExitStack() as stack:
        stack.enter_context(
            mock.patch.object(temporal, "postgres_server", side_effect=postgres)
        )
        stack.enter_context(
            mock.patch.object(temporal, "capture_proxy", side_effect=capture)
        )
        stack.enter_context(
            mock.patch.object(temporal, "temporal_server", side_effect=server)
        )
        stack.enter_context(
            mock.patch.object(temporal, "temporal_ports", return_value=PORTS)
        )
        stack.enter_context(
            mock.patch.object(temporal, "temporal_schema_commands", return_value=schema)
        )
        stack.enter_context(
            mock.patch.object(record, "_command", side_effect=command)
        )
        yield events, commands, configs, Workflows()


class TemporalRecordingTests(unittest.TestCase):
    def test_success_runs_schema_restarts_once_between_workloads_and_saves_gzip(self):
        with tempfile.TemporaryDirectory() as tmp, \
                patched_services() as (events, commands, configs, workflows):
            out = Path(tmp) / "out.wire.gz"
            temporal.record_temporal(out, workflows=workflows)
            self.assertEqual(events, [
                "postgres-enter:wire", "postgres-enter:visibility",
                "capture-enter:15432",
                "command:1", "command:2", "command:3", "command:4",
                "temporal-enter:26001", "config:server.yaml",
                "health:127.0.0.1:26001",
                "before:127.0.0.1:26001", "restart",
                "health:127.0.0.1:26001",
                "after:127.0.0.1:26001",
                "temporal-exit", "capture-exit",
                "postgres-exit:visibility", "postgres-exit:wire",
            ])
            self.assertEqual([path.name for path in Path(tmp).iterdir()], ["out.wire.gz"])
            data = out.read_bytes()
            self.assertEqual((data[:2], int.from_bytes(data[4:8], "little")), (b"\x1f\x8b", 0))
            self.assertEqual(gzip.decompress(data), b"wire-bytes\n")
            self.assertEqual(
                configs[0]["persistence"]["datastores"]["core"]["sql"]["connectAddr"],
                "127.0.0.1:25432",
            )
            self.assertEqual(
                configs[0]["persistence"]["datastores"]["visibility"]["sql"]["connectAddr"],
                "127.0.0.1:15433",
            )
            self.assertEqual(
                configs[0]["services"]["frontend"]["rpc"]["grpcPort"], 26001
            )
            self.assertEqual(
                commands, [["schema", "1"], ["schema", "2"], ["schema", "3"], ["schema", "4"]]
            )

    def test_failing_schema_stops_everything_and_leaves_no_output(self):
        with tempfile.TemporaryDirectory() as tmp, \
                patched_services(failure_after=1) as (events, commands, configs, workflows):
            out = Path(tmp) / "out.wire.gz"
            with self.assertRaisesRegex(RuntimeError, "schema failed"):
                temporal.record_temporal(out, workflows=workflows)
            self.assertFalse(out.exists())
            self.assertEqual(list(Path(tmp).iterdir()), [])
            self.assertEqual(events, [
                "postgres-enter:wire", "postgres-enter:visibility",
                "capture-enter:15432",
                "command:1", "command:2",
                "capture-exit",
                "postgres-exit:visibility", "postgres-exit:wire",
            ])
            self.assertEqual(len(commands), 2)

    def test_failing_schema_preserves_existing_output(self):
        with tempfile.TemporaryDirectory() as tmp, \
                patched_services(failure_after=1) as (events, commands, configs, workflows):
            out = Path(tmp) / "out.wire.gz"
            out.write_bytes(b"existing")
            with self.assertRaises(RuntimeError):
                temporal.record_temporal(out, workflows=workflows)
            self.assertEqual(out.read_bytes(), b"existing")
            self.assertEqual([path.name for path in Path(tmp).iterdir()], ["out.wire.gz"])

    def test_missing_sdk_reports_install_command_before_any_container(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out.wire.gz"
            stderr = io.StringIO()
            with mock.patch.dict(sys.modules, {"temporal_workflows": None}), \
                    mock.patch.object(record, "_command") as command, \
                    mock.patch.object(temporal, "postgres_server") as postgres, \
                    redirect_stderr(stderr):
                status = record.main(["temporal", "--out", str(out)])
            self.assertEqual(status, 1)
            lines = stderr.getvalue().splitlines()
            self.assertEqual(len(lines), 1)
            self.assertIn("testkit/apps/temporal-requirements.txt", lines[0])
            self.assertIn(INSTALL_COMMAND, lines[0])
            command.assert_not_called()
            postgres.assert_not_called()
            self.assertFalse(out.exists())
            self.assertEqual(list(Path(tmp).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
