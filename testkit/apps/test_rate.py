import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nextcloud
import rate
import redmine

APPS = Path(__file__).resolve().parent
RATE_SCRIPT = APPS / "rate.py"
SECRET_TABLE = "oc_secret_table"
SECRET_SQL = "SELECT secret_column FROM oc_secret_table"
SECRET_RELATION = 'relation "oc_secret_table" does not exist'


def valid_counts(application="redmine", **changes):
    data = {
        "app": application,
        "executed": 6781,
        "executed_passed": 6762,
        "distinct": 1941,
        "distinct_passed": 1937,
        "failures": {"42P01": 1, "other rows": 18},
        "problems": [],
    }
    data.update(changes)
    return data


def write_rate(directory, application, data):
    path = Path(directory) / f"app-{application}" / "rate.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, str):
        path.write_text(data)
    else:
        path.write_text(json.dumps(data))
    return path


def run_table(directory):
    return subprocess.run(
        [sys.executable, "-B", str(RATE_SCRIPT), "table", str(directory)],
        capture_output=True,
        text=True,
        timeout=60,
    )


def child(code, *arguments):
    return [sys.executable, "-c", code, *arguments]


def pass_step():
    return child("pass")


def marker_step(marker):
    code = (
        "import pathlib\n"
        f"pathlib.Path({str(marker)!r}).write_text('ran')\n"
    )
    return child(code)


def replay_step(application, payload=None, *, text=None, status=0, message=None):
    lines = [
        "import json, pathlib, sys",
        "out = pathlib.Path(sys.argv[sys.argv.index('--out') + 1])",
        "out.mkdir(parents=True, exist_ok=True)",
    ]
    if message is not None:
        lines.append(f"message = {message!r}")
        lines.append("(out / 'scoreboard.md').write_text(message)")
        lines.append("(out / 'details.txt').write_text(message)")
        lines.append("print(message)")
        lines.append("print(message, file=sys.stderr)")
    content = text if text is not None else json.dumps(payload)
    lines.append(f"content = {content!r}")
    lines.append("(out / 'rate.json').write_text(content)")
    lines.append("print(content)")
    lines.append("print(content, file=sys.stderr)")
    lines.append(f"raise SystemExit({status})")
    code = "\n".join(lines) + "\n"
    return child(
        code,
        "--recording",
        f"{{TEMP}}/{application}.wire.gz",
        "--out",
        f"{{TEMP}}/replay/{application}",
    )


def run_measure(application, out_root, steps, patch=""):
    program = (
        "import sys\n"
        f"sys.path.insert(0, {str(APPS)!r})\n"
        "from pathlib import Path\n"
        "import rate\n"
        f"rate.OUT = Path({str(out_root)!r})\n"
        f"STEPS = {steps!r}\n"
        "def commands(app, temp):\n"
        "    temp = str(temp)\n"
        "    return [(name, [part.replace('{TEMP}', temp) for part in argv], timeout) for name, argv, timeout in STEPS]\n"
        f"{patch}\n"
        "raise SystemExit(rate.measure(sys.argv[1], commands))\n"
    )
    return subprocess.run(
        [sys.executable, "-B", "-c", program, application],
        capture_output=True,
        text=True,
        timeout=180,
    )


class CheckCountsTests(unittest.TestCase):
    def test_accepts_valid_counts(self):
        data = valid_counts()
        self.assertEqual(rate.check_counts(data, "redmine"), data)

    def test_accepts_every_failure_kind_and_any_sqlstate(self):
        failures = {
            "00000": 1,
            "42P01": 2,
            "not sent": 3,
            "other rows": 4,
            "other answer": 5,
        }
        data = valid_counts(failures=failures)
        self.assertEqual(rate.check_counts(data, "redmine")["failures"], failures)

    def test_rejects_every_wrong_form(self):
        cases = []
        cases.append(("not an object", [], "redmine"))
        cases.append(("text", "redmine", "redmine"))
        for field in ("app", "executed", "distinct_passed", "failures", "problems"):
            bad = valid_counts()
            del bad[field]
            cases.append((f"missing {field}", bad, "redmine"))
        bad = valid_counts()
        bad[SECRET_TABLE] = 1
        cases.append(("extra field", bad, "redmine"))
        cases.append(("other application", valid_counts("nextcloud"), "redmine"))
        cases.append(("application not text", valid_counts(app=None), "redmine"))
        for field in ("executed", "executed_passed", "distinct", "distinct_passed"):
            bad = valid_counts()
            bad[field] = True
            if field in ("executed", "distinct"):
                bad[field + "_passed"] = 0
            cases.append((f"bool {field}", bad, "redmine"))
            bad = valid_counts()
            if field in ("executed", "distinct"):
                bad[field] = -1
                bad[field + "_passed"] = -1
            else:
                bad[field] = -1
            cases.append((f"negative {field}", bad, "redmine"))
            bad = valid_counts()
            bad[field] = "1"
            cases.append((f"text number {field}", bad, "redmine"))
        cases.append(("passed above all", valid_counts(executed_passed=6782), "redmine"))
        cases.append(("distinct passed above all", valid_counts(distinct_passed=1942), "redmine"))
        for failures in ([], "none", {"42p01": 1}, {"42P0": 1}, {"42P011": 1}, {"": 1}, {SECRET_TABLE: 1}):
            cases.append((f"bad failures {failures!r}", valid_counts(failures=failures), "redmine"))
        for count in (0, -1, "1", True):
            cases.append((f"bad failure count {count!r}", valid_counts(failures={"42P01": count}), "redmine"))
        for problems in ("none", {}, [SECRET_TABLE], ["boom"], [1]):
            cases.append((f"bad problems {problems!r}", valid_counts(problems=problems), "redmine"))
        for label, data, application in cases:
            with self.subTest(label):
                with self.assertRaises(rate.InvalidCounts):
                    rate.check_counts(data, application)


class TableFormatTests(unittest.TestCase):
    def test_percentage_rounds_down_to_one_decimal(self):
        self.assertEqual(rate._percent(1999, 2000), "99.9%")
        self.assertEqual(rate._percent(1, 3), "33.3%")
        self.assertEqual(rate._percent(2000, 2000), "100.0%")
        self.assertEqual(rate._percent(1, 2000), "0.0%")
        self.assertEqual(rate._percent(1, 1000), "0.1%")

    def test_failures_sort_by_count_then_word(self):
        self.assertEqual(
            rate._format_failures({"42P01": 1, "other rows": 18}),
            "18 other rows, 1 42P01",
        )
        self.assertEqual(
            rate._format_failures({"other rows": 2, "42P01": 2, "not sent": 3}),
            "3 not sent, 2 42P01, 2 other rows",
        )
        self.assertEqual(rate._format_failures({}), "none")


class DefaultCommandsTests(unittest.TestCase):
    def test_commands_use_pinned_images_and_the_expected_step_times(self):
        work = Path("/work")
        for application, image in (
            ("redmine", redmine.REDMINE_IMAGE),
            ("nextcloud", nextcloud.NEXTCLOUD_IMAGE),
        ):
            steps = rate._commands(application, work)
            self.assertEqual(
                [name for name, _, _ in steps],
                ["pulling the image", "recording", "replaying"],
            )
            self.assertEqual([timeout for _, _, timeout in steps], [900, 1800, 1800])
            self.assertEqual(steps[0][1], ["docker", "pull", image])
            self.assertEqual(
                steps[1][1],
                [
                    sys.executable,
                    "-B",
                    str(APPS / "record.py"),
                    application,
                    "--out",
                    str(work / f"{application}.wire.gz"),
                ],
            )
            self.assertEqual(
                steps[2][1],
                [
                    str(rate.TESTKIT),
                    "replay-app",
                    application,
                    "--recording",
                    str(work / f"{application}.wire.gz"),
                    "--out",
                    str(work / "replay" / application),
                ],
            )
        self.assertEqual(rate.STOP_WAIT, 60)

    def test_measure_refuses_other_applications(self):
        result = subprocess.run(
            [sys.executable, "-B", str(RATE_SCRIPT), "measure", "gitea"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("redmine", result.stderr)
        self.assertIn("nextcloud", result.stderr)


class MeasureSecrecyTests(unittest.TestCase):
    def test_recording_failure_hides_its_output_and_stops(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_root = Path(tmp) / "out"
            marker = Path(tmp) / "replay-ran"
            code = (
                "import sys\n"
                f"print({SECRET_SQL!r})\n"
                f"print({SECRET_SQL!r}, file=sys.stderr)\n"
                f"raise RuntimeError({SECRET_SQL!r})\n"
            )
            steps = [
                ("pulling the image", pass_step(), 10),
                ("recording", child(code), 10),
                ("replaying", marker_step(marker), 10),
            ]
            result = run_measure("redmine", out_root, steps)
            combined = result.stdout + result.stderr
            self.assertEqual(result.returncode, 1)
            self.assertNotIn(SECRET_SQL, combined)
            self.assertNotIn(SECRET_TABLE, combined)
            self.assertNotIn("Traceback", combined)
            self.assertEqual(
                result.stdout.splitlines(),
                [
                    "redmine: pulling the image ended with exit status 0",
                    "redmine: recording ended with exit status 1",
                ],
            )
            self.assertEqual(result.stderr, "")
            self.assertFalse(marker.exists())
            self.assertEqual(list(out_root.iterdir()), [])

    def test_replay_failure_hides_table_names_and_keeps_checked_numbers(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_root = Path(tmp) / "out"
            payload = valid_counts(
                "redmine",
                failures={"42P01": 1, "other rows": 18},
            )
            steps = [
                ("pulling the image", pass_step(), 10),
                ("recording", pass_step(), 10),
                (
                    "replaying",
                    replay_step(
                        "redmine",
                        payload,
                        status=1,
                        message=SECRET_RELATION,
                    ),
                    10,
                ),
            ]
            result = run_measure("redmine", out_root, steps)
            combined = result.stdout + result.stderr
            self.assertEqual(result.returncode, 1)
            self.assertNotIn(SECRET_TABLE, combined)
            self.assertNotIn("does not exist", combined)
            self.assertNotIn("Traceback", combined)
            self.assertNotIn("{", combined)
            self.assertEqual(
                result.stdout.splitlines(),
                [
                    "redmine: pulling the image ended with exit status 0",
                    "redmine: recording ended with exit status 0",
                    "redmine: replaying ended with exit status 1",
                ],
            )
            self.assertEqual(result.stderr, "")
            target = out_root / "app-redmine" / "rate.json"
            self.assertTrue(target.exists())
            self.assertEqual(json.loads(target.read_text()), payload)
            self.assertNotIn(SECRET_TABLE, target.read_text())
            self.assertEqual(
                [path for path in out_root.rglob("*") if path.is_file()],
                [target],
            )
            self.assertEqual(
                sorted(path.name for path in out_root.iterdir()),
                ["app-redmine"],
            )
            self.assertEqual(
                [path.name for path in target.parent.iterdir()],
                ["rate.json"],
            )

    def test_malformed_counts_are_refused_without_showing_them(self):
        bad_json = '{"app": "' + SECRET_TABLE + '"'
        cases = [
            ("failure key", valid_counts(failures={SECRET_TABLE: 1}), None),
            ("problem", valid_counts(problems=[SECRET_TABLE]), None),
            ("application", valid_counts(SECRET_TABLE), None),
            ("extra field", {**valid_counts(), SECRET_TABLE: 1}, None),
            ("text number", valid_counts(executed=SECRET_TABLE), None),
            ("bool number", valid_counts(executed_passed=True), None),
            ("broken json", None, bad_json),
        ]
        for label, payload, raw_text in cases:
            with self.subTest(label), tempfile.TemporaryDirectory() as tmp:
                out_root = Path(tmp) / "out"
                steps = [
                    ("pulling the image", pass_step(), 10),
                    ("recording", pass_step(), 10),
                    (
                        "replaying",
                        replay_step(
                            "redmine",
                            payload,
                            text=raw_text,
                            status=0,
                        ),
                        10,
                    ),
                ]
                result = run_measure("redmine", out_root, steps)
                combined = result.stdout + result.stderr
                self.assertEqual(result.returncode, 1)
                self.assertNotIn(SECRET_TABLE, combined)
                self.assertNotIn("Traceback", combined)
                self.assertEqual(
                    result.stdout.splitlines(),
                    [
                        "redmine: pulling the image ended with exit status 0",
                        "redmine: recording ended with exit status 0",
                        "redmine: replaying ended with exit status 0",
                        "redmine: the counts are not in the expected form",
                    ],
                )
                self.assertEqual(result.stderr, "")
                self.assertFalse((out_root / "app-redmine" / "rate.json").exists())
                self.assertEqual(list(out_root.rglob("*")), [])

    def test_timeout_stops_the_step_and_removes_the_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_root = Path(tmp) / "out"
            marker = Path(tmp) / "replay-ran"
            steps = [
                ("pulling the image", pass_step(), 10),
                ("recording", child("import time\ntime.sleep(30)\n"), 1),
                ("replaying", marker_step(marker), 10),
            ]
            started = time.monotonic()
            result = run_measure("redmine", out_root, steps)
            elapsed = time.monotonic() - started
            self.assertLess(elapsed, 20)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(
                result.stdout.splitlines(),
                [
                    "redmine: pulling the image ended with exit status 0",
                    "redmine: recording was stopped after 1 seconds",
                ],
            )
            self.assertEqual(result.stderr, "")
            self.assertFalse(marker.exists())
            self.assertEqual(list(out_root.iterdir()), [])

    def test_timeout_kills_a_child_that_ignores_sigint(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_root = Path(tmp) / "out"
            marker = Path(tmp) / "replay-ran"
            code = (
                "import signal, time\n"
                "signal.signal(signal.SIGINT, signal.SIG_IGN)\n"
                "time.sleep(30)\n"
            )
            steps = [
                ("pulling the image", pass_step(), 10),
                ("recording", child(code), 1),
                ("replaying", marker_step(marker), 10),
            ]
            started = time.monotonic()
            result = run_measure(
                "redmine",
                out_root,
                steps,
                patch="rate.STOP_WAIT = 0.5",
            )
            elapsed = time.monotonic() - started
            self.assertLess(elapsed, 20)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(
                result.stdout.splitlines(),
                [
                    "redmine: pulling the image ended with exit status 0",
                    "redmine: recording was stopped after 1 seconds",
                ],
            )
            self.assertEqual(result.stderr, "")
            self.assertFalse(marker.exists())
            self.assertEqual(list(out_root.iterdir()), [])

    def test_program_that_cannot_start_stops_the_commands(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_root = Path(tmp) / "out"
            recording_marker = Path(tmp) / "recording-ran"
            replay_marker = Path(tmp) / "replay-ran"
            steps = [
                ("pulling the image", ["/nonexistent-tenax-rate-command"], 10),
                ("recording", marker_step(recording_marker), 10),
                ("replaying", marker_step(replay_marker), 10),
            ]
            result = run_measure("redmine", out_root, steps)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(
                result.stdout.splitlines(),
                ["redmine: pulling the image could not start"],
            )
            self.assertEqual(result.stderr, "")
            self.assertFalse(recording_marker.exists())
            self.assertFalse(replay_marker.exists())
            self.assertEqual(list(out_root.iterdir()), [])

    def test_exception_while_reading_counts_hides_its_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_root = Path(tmp) / "out"
            payload = valid_counts("redmine")
            steps = [
                ("pulling the image", pass_step(), 10),
                ("recording", pass_step(), 10),
                ("replaying", replay_step("redmine", payload, status=0), 10),
            ]
            patch = (
                "rate._read_counts = lambda path, application: "
                f"(_ for _ in ()).throw(RuntimeError({SECRET_TABLE!r}))"
            )
            result = run_measure("redmine", out_root, steps, patch=patch)
            combined = result.stdout + result.stderr
            self.assertEqual(result.returncode, 1)
            self.assertNotIn(SECRET_TABLE, combined)
            self.assertNotIn("Traceback", combined)
            self.assertEqual(
                result.stdout.splitlines(),
                [
                    "redmine: pulling the image ended with exit status 0",
                    "redmine: recording ended with exit status 0",
                    "redmine: replaying ended with exit status 0",
                    "redmine: replaying could not finish",
                ],
            )
            self.assertEqual(result.stderr, "")
            self.assertFalse((out_root / "app-redmine" / "rate.json").exists())
            self.assertEqual(list(out_root.rglob("*")), [])

    def test_success_rewrites_only_the_checked_numbers(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_root = Path(tmp) / "out"
            payload = valid_counts(
                "redmine",
                executed=10,
                executed_passed=9,
                distinct=5,
                distinct_passed=4,
                failures={"42P01": 1},
                problems=[],
            )
            pretty = json.dumps(payload, indent=2)
            steps = [
                ("pulling the image", pass_step(), 10),
                ("recording", pass_step(), 10),
                ("replaying", replay_step("redmine", text=pretty, status=0), 10),
            ]
            result = run_measure("redmine", out_root, steps)
            self.assertEqual(result.returncode, 0)
            self.assertEqual(
                result.stdout.splitlines(),
                [
                    "redmine: pulling the image ended with exit status 0",
                    "redmine: recording ended with exit status 0",
                    "redmine: replaying ended with exit status 0",
                ],
            )
            self.assertEqual(result.stderr, "")
            target = out_root / "app-redmine" / "rate.json"
            self.assertEqual(target.read_text(), json.dumps(payload))
            self.assertEqual(
                [path for path in out_root.rglob("*") if path.is_file()],
                [target],
            )
            self.assertEqual(
                sorted(path.name for path in out_root.iterdir()),
                ["app-redmine"],
            )

    def test_problems_fail_and_are_printed_as_fixed_words(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_root = Path(tmp) / "out"
            payload = valid_counts(
                "redmine",
                executed=0,
                executed_passed=0,
                distinct=0,
                distinct_passed=0,
                failures={},
                problems=["the replay broke off", "XX000"],
            )
            steps = [
                ("pulling the image", pass_step(), 10),
                ("recording", pass_step(), 10),
                ("replaying", replay_step("redmine", payload, status=0), 10),
            ]
            result = run_measure("redmine", out_root, steps)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(
                result.stdout.splitlines(),
                [
                    "redmine: pulling the image ended with exit status 0",
                    "redmine: recording ended with exit status 0",
                    "redmine: replaying ended with exit status 0",
                    "redmine: the replay broke off",
                    "redmine: XX000",
                ],
            )
            self.assertEqual(result.stderr, "")
            target = out_root / "app-redmine" / "rate.json"
            self.assertEqual(json.loads(target.read_text()), payload)

    def test_replay_failure_without_a_rate_file_ends_with_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_root = Path(tmp) / "out"
            code = (
                "import sys\n"
                f"print({SECRET_SQL!r})\n"
                f"print({SECRET_SQL!r}, file=sys.stderr)\n"
                "raise SystemExit(1)\n"
            )
            steps = [
                ("pulling the image", pass_step(), 10),
                ("recording", pass_step(), 10),
                ("replaying", child(code), 10),
            ]
            result = run_measure("redmine", out_root, steps)
            combined = result.stdout + result.stderr
            self.assertEqual(result.returncode, 1)
            self.assertNotIn(SECRET_TABLE, combined)
            self.assertEqual(
                result.stdout.splitlines(),
                [
                    "redmine: pulling the image ended with exit status 0",
                    "redmine: recording ended with exit status 0",
                    "redmine: replaying ended with exit status 1",
                ],
            )
            self.assertEqual(result.stderr, "")
            self.assertEqual(list(out_root.rglob("*")), [])


class TableCommandTests(unittest.TestCase):
    def test_table_has_five_rows_in_fixed_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            committed = root / "rates-committed"
            made = root / "rates-made"
            write_rate(
                committed,
                "gitea",
                valid_counts(
                    "gitea",
                    executed=1863,
                    executed_passed=1863,
                    distinct=695,
                    distinct_passed=695,
                    failures={},
                ),
            )
            write_rate(
                committed,
                "keycloak",
                valid_counts(
                    "keycloak",
                    executed=200,
                    executed_passed=150,
                    distinct=100,
                    distinct_passed=75,
                    failures={"23505": 2},
                ),
            )
            write_rate(
                committed,
                "temporal",
                valid_counts(
                    "temporal",
                    executed=10,
                    executed_passed=10,
                    distinct=10,
                    distinct_passed=10,
                    failures={},
                ),
            )
            write_rate(made, "redmine", valid_counts("redmine"))
            write_rate(
                made,
                "nextcloud",
                valid_counts(
                    "nextcloud",
                    executed=2,
                    executed_passed=1,
                    distinct=2,
                    distinct_passed=1,
                    failures={"not sent": 1},
                ),
            )
            result = run_table(root)
            self.assertEqual(result.returncode, 0)
            self.assertEqual(result.stderr, "")
            self.assertEqual(
                result.stdout.splitlines(),
                [
                    "## Recorded applications",
                    "",
                    "| Application | Executions like PostgreSQL | Distinct statements like PostgreSQL | Failed executions by SQLSTATE or kind | Problems |",
                    "|---|---|---|---|---|",
                    "| Gitea | 1,863 of 1,863 (100.0%) | 695 of 695 (100.0%) | none | none |",
                    "| Keycloak | 150 of 200 (75.0%) | 75 of 100 (75.0%) | 2 23505 | none |",
                    "| Temporal | 10 of 10 (100.0%) | 10 of 10 (100.0%) | none | none |",
                    "| Redmine | 6,762 of 6,781 (99.7%) | 1,937 of 1,941 (99.7%) | 18 other rows, 1 42P01 | none |",
                    "| Nextcloud | 1 of 2 (50.0%) | 1 of 2 (50.0%) | 1 not sent | none |",
                ],
            )

    def test_missing_applications_show_not_run_here_and_not_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for application in ("gitea", "keycloak", "temporal"):
                write_rate(root, application, valid_counts(application))
            result = run_table(root)
            self.assertEqual(result.returncode, 0)
            self.assertNotIn("0 of 0", result.stdout)
            rows = result.stdout.splitlines()[4:]
            self.assertEqual(
                rows,
                [
                    "| Gitea | 6,762 of 6,781 (99.7%) | 1,937 of 1,941 (99.7%) | 18 other rows, 1 42P01 | none |",
                    "| Keycloak | 6,762 of 6,781 (99.7%) | 1,937 of 1,941 (99.7%) | 18 other rows, 1 42P01 | none |",
                    "| Temporal | 6,762 of 6,781 (99.7%) | 1,937 of 1,941 (99.7%) | 18 other rows, 1 42P01 | none |",
                    "| Redmine | not run here | | | |",
                    "| Nextcloud | not run here | | | |",
                ],
            )

    def test_no_files_at_all_shows_all_not_run_here(self):
        with tempfile.TemporaryDirectory() as tmp:
            for directory in (Path(tmp), Path(tmp) / "missing"):
                result = run_table(directory)
                self.assertEqual(result.returncode, 0)
                self.assertEqual(result.stderr, "")
                rows = result.stdout.splitlines()[4:]
                self.assertEqual(
                    rows,
                    [
                        "| Gitea | not run here | | | |",
                        "| Keycloak | not run here | | | |",
                        "| Temporal | not run here | | | |",
                        "| Redmine | not run here | | | |",
                        "| Nextcloud | not run here | | | |",
                    ],
                )

    def test_percentage_rounds_down(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_rate(
                root,
                "redmine",
                valid_counts(
                    "redmine",
                    executed=2000,
                    executed_passed=1999,
                    distinct=1000,
                    distinct_passed=1000,
                    failures={},
                ),
            )
            result = run_table(root)
            self.assertEqual(result.returncode, 0)
            row = next(
                line
                for line in result.stdout.splitlines()
                if line.startswith("| Redmine |")
            )
            self.assertEqual(
                row,
                "| Redmine | 1,999 of 2,000 (99.9%) | 1,000 of 1,000 (100.0%) | none | none |",
            )

    def test_problems_show_and_zero_executions_show_no_numbers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_rate(
                root,
                "gitea",
                valid_counts(
                    "gitea",
                    executed=10,
                    executed_passed=10,
                    distinct=10,
                    distinct_passed=10,
                    failures={},
                    problems=["damaged data", "XX000"],
                ),
            )
            write_rate(
                root,
                "redmine",
                valid_counts(
                    "redmine",
                    executed=0,
                    executed_passed=0,
                    distinct=0,
                    distinct_passed=0,
                    failures={},
                    problems=["the replay broke off"],
                ),
            )
            write_rate(
                root,
                "nextcloud",
                valid_counts(
                    "nextcloud",
                    executed=0,
                    executed_passed=0,
                    distinct=0,
                    distinct_passed=0,
                    failures={},
                    problems=[],
                ),
            )
            result = run_table(root)
            self.assertEqual(result.returncode, 0)
            rows = result.stdout.splitlines()[4:]
            self.assertEqual(
                rows,
                [
                    "| Gitea | 10 of 10 (100.0%) | 10 of 10 (100.0%) | none | damaged data, XX000 |",
                    "| Keycloak | not run here | | | |",
                    "| Temporal | not run here | | | |",
                    "| Redmine | no numbers | | | the replay broke off |",
                    "| Nextcloud | not run here | | | |",
                ],
            )

    def test_file_in_wrong_form_prints_only_its_place(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bad = write_rate(
                root,
                "redmine",
                valid_counts(
                    "redmine",
                    failures={SECRET_TABLE: 1},
                ),
            )
            result = run_table(root)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, str(bad) + "\n")
            self.assertEqual(result.stderr, "")
            self.assertNotIn(SECRET_TABLE, result.stdout)
            self.assertNotIn("## Recorded applications", result.stdout)
            unknown_dir = root / "app-other"
            unknown_dir.mkdir()
            unknown = unknown_dir / "rate.json"
            unknown.write_text(json.dumps(valid_counts("other")))
            bad.unlink()
            result = run_table(root)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, str(unknown) + "\n")
            self.assertEqual(result.stderr, "")

    def test_two_files_for_one_application_are_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = write_rate(root / "a", "gitea", valid_counts("gitea"))
            second = write_rate(root / "b", "gitea", valid_counts("gitea"))
            result = run_table(root)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stderr, "")
            self.assertEqual(result.stdout.splitlines(), [str(first), str(second)])
            self.assertNotIn("## Recorded applications", result.stdout)


if __name__ == "__main__":
    unittest.main()
