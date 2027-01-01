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
