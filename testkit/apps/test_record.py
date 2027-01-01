import gzip
import sys
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import record


@contextmanager
def patched_services(wire_bytes=b"wire-bytes\n"):
    exits = []
    work_dirs = []

    @contextmanager
    def lifecycle(name, value):
        try:
            yield value
        finally:
            exits.append(name)

    @contextmanager
    def capture(upstream_port, stop_path, wire_path):
        try:
            yield 25432
        finally:
            exits.append("capture")
            work_dirs.append(Path(wire_path).parent)
            Path(wire_path).write_bytes(wire_bytes)

    with mock.patch.object(
        record,
        "postgres_server",
        side_effect=lambda password: lifecycle("postgres", 15432),
    ), mock.patch.object(
        record,
        "gitea_server",
        side_effect=lambda *args: lifecycle(
            "gitea",
            ("http://127.0.0.1:18300", "tenax-apps-gitea-test", lambda: None),
        ),
    ), mock.patch.object(record, "create_gitea_user"), mock.patch.object(
        record,
        "capture_proxy",
        side_effect=capture,
    ):
        yield exits, work_dirs


class GiteaExerciseTests(unittest.TestCase):
    def test_exercise_uses_returned_issue_and_pr_ids_and_second_reviewer(self):
        def respond(method, url, **kwargs):
            if url.endswith("/issues"):
                return {"number": 17}
            if url.endswith("/pulls"):
                return {"number": 23}
            if url.endswith("/issues/search"):
                return []
            if url.endswith("/search"):
                return {"data": []}
            return {}

        request = mock.Mock(side_effect=respond)
        record.exercise_gitea(
            "http://127.0.0.1:18300",
            request,
            owner="alice-record",
            other="bob-record",
            password="record-password",
            repo="record-repo",
            branch="record-branch",
            path="record.txt",
        )
        calls = request.call_args_list
        comments = [
            call for call in calls
            if call.args[0] == "POST" and call.args[1].endswith("/issues/17/comments")
        ]
        self.assertEqual(len(comments), 1)
        reviews = [
            call for call in calls
            if call.args[0] == "POST" and call.args[1].endswith("/pulls/23/reviews")
        ]
        self.assertEqual(len(reviews), 1)
        self.assertEqual(reviews[0].kwargs["username"], "bob-record")
        self.assertEqual(reviews[0].kwargs["password"], "record-password")


class PostgresServerTests(unittest.TestCase):
    def test_uses_local_oracle_image_without_trust_auth(self):
        commands = []

        def fake_command(args, timeout=None):
            commands.append(args)
            if args[:2] == ["docker", "port"]:
                return mock.Mock(stdout="127.0.0.1:15432\n")
            return mock.Mock(stdout="")

        with mock.patch.object(
            record,
            "_command",
            side_effect=fake_command,
        ), mock.patch.object(record, "_wait_postgres"), mock.patch.object(
            record,
            "_stop_container",
        ):
            with record.postgres_server("throwaway-secret") as port:
                self.assertEqual(port, 15432)
        run = next(args for args in commands if args[:2] == ["docker", "run"])
        envs = {}
        for index, item in enumerate(run[:-1]):
            if item == "--env":
                key, value = run[index + 1].split("=", 1)
                envs[key] = value
        self.assertIn("tenax-oracle:18.6", run)
        self.assertFalse(any("postgres:18.6@" in item for item in run))
        self.assertEqual(
            envs.get("POSTGRES_INITDB_ARGS"),
            "--no-locale --encoding=UTF8",
        )
        self.assertEqual(envs.get("POSTGRES_PASSWORD"), "throwaway-secret")
        self.assertNotIn("POSTGRES_HOST_AUTH_METHOD", envs)
        self.assertFalse(any("trust" in value.lower() for value in envs.values()))


class RawRequestTests(unittest.TestCase):
    def test_raw_request_sends_path_query_headers_and_basic_auth(self):
        response = mock.Mock()
        response.read.return_value = b"ok"
        response.status = 200
        response.getheaders.return_value = [("X-Test", "yes")]
        connection = mock.Mock()
        connection.getresponse.return_value = response
        with mock.patch.object(
            record.http.client, "HTTPConnection", return_value=connection,
        ) as connection_type:
            status, headers, body = record._raw_request(
                "GET",
                "http://127.0.0.1:18080/status.php?x=1",
                headers={"X-Request": "yes"},
                username="user",
                password="secret",
            )
        self.assertEqual(status, 200)
        self.assertEqual(headers, [("X-Test", "yes")])
        self.assertEqual(body, b"ok")
        connection_type.assert_called_once_with("127.0.0.1", 18080, timeout=30)
        self.assertEqual(connection.request.call_args.args[0], "GET")
        self.assertEqual(connection.request.call_args.args[1], "/status.php?x=1")
        sent = connection.request.call_args.kwargs["headers"]
        self.assertEqual(sent["X-Request"], "yes")
        self.assertTrue(sent["Authorization"].startswith("Basic "))
        connection.close.assert_called_once()


class LoopbackTests(unittest.TestCase):
    def test_listens_only_on_ipv4_loopback(self):
        header = "  sl  local_address rem_address   st tx_queue rx_queue tr tm->when retrnsmt   uid  timeout inode"

        def entry(address):
            return f"   0: {address} 00000000:0000 0A 00000000:00000000 00:00000000 00000000 0 0 0"

        port = f"{18080:04X}"
        loopback = header + "\n" + entry(f"0100007F:{port}") + "\n"
        wildcard = header + "\n" + entry(f"00000000:{port}") + "\n"
        ipv6_wildcard = header + "\n" + entry(f"{'0' * 32}:{port}") + "\n"
        both = header + "\n" + entry(f"0100007F:{port}") + "\n" + entry(f"00000000:{port}") + "\n"
        self.assertTrue(record._listens_on_loopback_only(18080, loopback, ""))
        self.assertFalse(record._listens_on_loopback_only(18080, wildcard, ""))
        self.assertFalse(record._listens_on_loopback_only(18080, header + "\n", ipv6_wildcard))
        self.assertFalse(record._listens_on_loopback_only(18080, header + "\n", ""))
        self.assertFalse(record._listens_on_loopback_only(18080, both, ""))

    def test_require_loopback_names_the_application(self):
        with mock.patch.object(record.Path, "read_text", return_value=""):
            with self.assertRaisesRegex(
                RuntimeError, "Nextcloud is not listening only on 127.0.0.1",
            ):
                record._require_loopback("Nextcloud", 18080)
        with mock.patch.object(record.Path, "read_text", side_effect=OSError):
            with self.assertRaisesRegex(
                RuntimeError, "Nextcloud listening addresses could not be read",
            ):
                record._require_loopback("Nextcloud", 18080)


class CommandEnvironmentTests(unittest.TestCase):
    def test_env_merges_with_process_and_none_keeps_default(self):
        result = mock.Mock(returncode=0, stdout="", stderr="")
        with mock.patch.object(record.subprocess, "run", return_value=result) as run:
            record._command(["docker", "run"], timeout=5, env={"SECRET": "value"})
        env = run.call_args.kwargs.get("env")
        self.assertEqual(env.get("SECRET"), "value")
        self.assertEqual(env.get("PATH"), record.os.environ.get("PATH"))
        with mock.patch.object(record.subprocess, "run", return_value=result) as run:
            record._command(["docker", "run"])
        self.assertIsNone(run.call_args.kwargs.get("env"))


class RecordingLifecycleTests(unittest.TestCase):
    def test_failure_keeps_output_and_cleans_up(self):
        with tempfile.TemporaryDirectory() as tmp, patched_services() as (exits, work_dirs):
            out = Path(tmp) / "out.wire.gz"
            out.write_bytes(b"existing")
            with self.assertRaises(RuntimeError):
                record.record_gitea(
                    out,
                    request=mock.Mock(),
                    exercise=mock.Mock(side_effect=RuntimeError("boom")),
                )
            self.assertEqual(out.read_bytes(), b"existing")
            self.assertEqual(
                [path.name for path in Path(tmp).iterdir()],
                ["out.wire.gz"],
            )
            self.assertEqual(set(exits), {"gitea", "capture", "postgres"})
            self.assertTrue(all(not path.exists() for path in work_dirs))

    def test_success_writes_gzip_with_zero_mtime(self):
        with tempfile.TemporaryDirectory() as tmp, patched_services() as (exits, work_dirs):
            out = Path(tmp) / "out.wire.gz"
            exercise = mock.Mock()
            record.record_gitea(out, request=mock.Mock(), exercise=exercise)
            data = out.read_bytes()
            self.assertEqual(data[:2], b"\x1f\x8b")
            self.assertEqual(int.from_bytes(data[4:8], "little"), 0)
            self.assertEqual(gzip.decompress(data), b"wire-bytes\n")
            self.assertEqual(
                [path.name for path in Path(tmp).iterdir()],
                ["out.wire.gz"],
            )
            self.assertEqual(set(exits), {"gitea", "capture", "postgres"})
            self.assertTrue(all(not path.exists() for path in work_dirs))
            exercise.assert_called_once()

    def test_refused_host_name_leaves_no_output(self):
        host = "leaky-host-name"
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out.wire.gz"
            for forbidden in (host, host.encode("utf-8").hex()):
                wire = f"before {forbidden} after\n".encode("utf-8")
                with patched_services(wire) as (exits, work_dirs):
                    with mock.patch.object(record.socket, "gethostname", return_value=host):
                        with self.assertRaises(RuntimeError) as caught:
                            record.record_gitea(
                                out,
                                request=mock.Mock(),
                                exercise=mock.Mock(),
                            )
                self.assertFalse(out.exists())
                self.assertEqual(list(Path(tmp).iterdir()), [])
                self.assertEqual(set(exits), {"gitea", "capture", "postgres"})
                self.assertTrue(all(not path.exists() for path in work_dirs))
                self.assertNotIn(forbidden, str(caught.exception))

    def test_refused_home_directory_keeps_existing_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = str(Path(tmp) / "private-home")
            out = Path(tmp) / "out.wire.gz"
            for forbidden in (home, home.encode("utf-8").hex()):
                wire = f"before {forbidden} after\n".encode("utf-8")
                out.write_bytes(b"existing")
                with patched_services(wire) as (exits, work_dirs), \
                        mock.patch.object(record.Path, "home", return_value=Path(home)):
                    with self.assertRaises(RuntimeError) as caught:
                        record.record_gitea(
                            out,
                            request=mock.Mock(),
                            exercise=mock.Mock(),
                        )
                self.assertEqual(out.read_bytes(), b"existing")
                self.assertEqual([path.name for path in Path(tmp).iterdir()], ["out.wire.gz"])
                self.assertEqual(set(exits), {"gitea", "capture", "postgres"})
                self.assertTrue(all(not path.exists() for path in work_dirs))
                self.assertNotIn(forbidden, str(caught.exception))


if __name__ == "__main__":
    unittest.main()
