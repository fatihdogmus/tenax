import argparse
import json
import re
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "testkit" / "out"
TESTKIT = OUT / "testkit"
RECORD_SCRIPT = Path(__file__).resolve().parent / "record.py"
APPLICATIONS = ("gitea", "keycloak", "temporal", "redmine", "nextcloud")
MEASURED_APPLICATIONS = ("redmine", "nextcloud")
NAMES = {
    "gitea": "Gitea",
    "keycloak": "Keycloak",
    "temporal": "Temporal",
    "redmine": "Redmine",
    "nextcloud": "Nextcloud",
}
FIELDS = (
    "app",
    "executed",
    "executed_passed",
    "distinct",
    "distinct_passed",
    "failures",
    "problems",
)
FAILURE_KINDS = ("not sent", "other rows", "other answer")
PROBLEMS = (
    "the replay broke off",
    "Tenax did not stop cleanly",
    "XX000",
    "damaged data",
    "incomplete data check",
)
SQLSTATE = re.compile(r"[0-9A-Z]{5}")
IMAGE_TIMEOUT = 900
STEP_TIMEOUT = 1800
STOP_WAIT = 60


class InvalidCounts(Exception):
    pass


def _image(application):
    if application == "redmine":
        import redmine

        return redmine.REDMINE_IMAGE
    import nextcloud

    return nextcloud.NEXTCLOUD_IMAGE


def _commands(application, work_dir):
    wire = work_dir / f"{application}.wire.gz"
    return [
        (
            "pulling the image",
            ["docker", "pull", _image(application)],
            IMAGE_TIMEOUT,
        ),
        (
            "recording",
            [
                sys.executable,
                "-B",
                str(RECORD_SCRIPT),
                application,
                "--out",
                str(wire),
            ],
            STEP_TIMEOUT,
        ),
        (
            "replaying",
            [
                str(TESTKIT),
                "replay-app",
                application,
                "--recording",
                str(wire),
                "--out",
                str(work_dir / "replay" / application),
            ],
            STEP_TIMEOUT,
        ),
    ]


def _number(data, key):
    value = data.get(key)
    if type(value) is not int or value < 0:
        raise InvalidCounts()
    return value


def check_counts(data, application):
    if not isinstance(data, dict):
        raise InvalidCounts()
    if set(data) != set(FIELDS):
        raise InvalidCounts()
    if data["app"] not in APPLICATIONS or data["app"] != application:
        raise InvalidCounts()
    executed = _number(data, "executed")
    executed_passed = _number(data, "executed_passed")
    distinct = _number(data, "distinct")
    distinct_passed = _number(data, "distinct_passed")
    if executed_passed > executed or distinct_passed > distinct:
        raise InvalidCounts()
    failures = data["failures"]
    if not isinstance(failures, dict):
        raise InvalidCounts()
    checked_failures = {}
    for key, count in failures.items():
        if SQLSTATE.fullmatch(key) is None and key not in FAILURE_KINDS:
            raise InvalidCounts()
        if type(count) is not int or count <= 0:
            raise InvalidCounts()
        checked_failures[key] = count
    problems = data["problems"]
    if not isinstance(problems, list):
        raise InvalidCounts()
    checked_problems = []
    for problem in problems:
        if not isinstance(problem, str) or problem not in PROBLEMS:
            raise InvalidCounts()
        checked_problems.append(problem)
    return {
        "app": application,
        "executed": executed,
        "executed_passed": executed_passed,
        "distinct": distinct,
        "distinct_passed": distinct_passed,
        "failures": checked_failures,
        "problems": checked_problems,
    }


def _read_counts(path, application):
    try:
        data = json.loads(Path(path).read_text())
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise InvalidCounts() from None
    return check_counts(data, application)


def _write_counts(application, counts):
    target = OUT / f"app-{application}" / "rate.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(counts))


def _run_step(application, name, argv, timeout):
    try:
        process = subprocess.Popen(
            argv,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except OSError:
        print(f"{application}: {name} could not start")
        return 1
    try:
        status = process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        process.send_signal(signal.SIGINT)
        try:
            process.wait(timeout=STOP_WAIT)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
        print(f"{application}: {name} was stopped after {timeout} seconds")
        return 1
    print(f"{application}: {name} ended with exit status {status}")
    return status


def measure(application, commands=None):
    step = "pulling the image"
    try:
        OUT.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(
            prefix=f"rate-{application}-", dir=OUT
        ) as work:
            work_dir = Path(work)
            steps = (
                _commands(application, work_dir)
                if commands is None
                else commands(application, work_dir)
            )
            for name, argv, timeout in steps[:-1]:
                step = name
                if _run_step(application, name, argv, timeout) != 0:
                    return 1
            name, argv, timeout = steps[-1]
            step = name
            replay_status = _run_step(application, name, argv, timeout)
            rate_path = work_dir / "replay" / application / "rate.json"
            if not rate_path.exists():
                if replay_status == 0:
                    print(f"{application}: the counts are not in the expected form")
                return 1
            try:
                counts = _read_counts(rate_path, application)
            except InvalidCounts:
                print(f"{application}: the counts are not in the expected form")
                return 1
            _write_counts(application, counts)
            for problem in counts["problems"]:
                print(f"{application}: {problem}")
            if replay_status != 0 or counts["problems"]:
                return 1
            return 0
    except Exception:
        print(f"{application}: {step} could not finish")
        return 1


def _percent(passed, total):
    tenths = passed * 1000 // total
    return f"{tenths // 10}.{tenths % 10}%"


def _share(passed, total):
    return f"{passed:,} of {total:,} ({_percent(passed, total)})"


def _format_failures(failures):
    if not failures:
        return "none"
    ordered = sorted(failures.items(), key=lambda item: (-item[1], item[0]))
    return ", ".join(f"{count} {key}" for key, count in ordered)


def _table_row(application, counts):
    name = NAMES[application]
    if counts is None:
        return f"| {name} | not run here | | | |"
    if counts["executed"] == 0:
        if counts["problems"]:
            problems = ", ".join(counts["problems"])
            return f"| {name} | no numbers | | | {problems} |"
        return f"| {name} | not run here | | | |"
    executions = _share(counts["executed_passed"], counts["executed"])
    distinct = _share(counts["distinct_passed"], counts["distinct"])
    failures = _format_failures(counts["failures"])
    problems = ", ".join(counts["problems"]) if counts["problems"] else "none"
    return f"| {name} | {executions} | {distinct} | {failures} | {problems} |"


def table(directory):
    checked_by_application = {}
    paths_by_application = {}
    root = Path(directory)
    paths = sorted(root.rglob("rate.json")) if root.is_dir() else []
    for path in paths:
        try:
            data = json.loads(path.read_text())
            if not isinstance(data, dict):
                raise InvalidCounts()
            application = data.get("app")
            checked = check_counts(data, application)
        except Exception:
            print(path)
            return 1
        if application in checked_by_application:
            print(paths_by_application[application])
            print(path)
            return 1
        checked_by_application[application] = checked
        paths_by_application[application] = path
    lines = [
        "## Recorded applications",
        "",
        "| Application | Executions like PostgreSQL | Distinct statements like PostgreSQL | Failed executions by SQLSTATE or kind | Problems |",
        "|---|---|---|---|---|",
    ]
    for application in APPLICATIONS:
        lines.append(_table_row(application, checked_by_application.get(application)))
    sys.stdout.write("\n".join(lines) + "\n")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="rate.py")
    commands = parser.add_subparsers(dest="command", required=True)
    measure_parser = commands.add_parser("measure")
    measure_parser.add_argument("application", choices=MEASURED_APPLICATIONS)
    table_parser = commands.add_parser("table")
    table_parser.add_argument("directory")
    args = parser.parse_args(argv)
    if args.command == "measure":
        return measure(args.application)
    return table(args.directory)


if __name__ == "__main__":
    raise SystemExit(main())
