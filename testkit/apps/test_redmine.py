import json
import re
import sys
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import record
import redmine

IMAGE = "redmine@sha256:2685256daeb2d44719ea85312ff86862735459d36137a0e35ef32bfab5f8d128"
ADMIN_PASSWORD = "fake-admin-password"
USER_PASSWORD = "fake-user-password"
BASE = "http://127.0.0.1:18080"


def _token(args, flag):
    index = args.index(flag) + 1
    return args[index]


class FakeRedmine:
    def __init__(self):
        self.next_id = 5000
        self.calls = []
        self.raw_calls = []
        self.users = {}
        self.user_ids = []
        self.groups = {}
        self.projects = {}
        self.versions = {}
        self.categories = {}
        self.issues = {}
        self.issue_ids = []
        self.time_entries = {}
        self.time_entry_ids = []
        self.uploads = {}
        self.wiki = {}
        self.deleted = set()
        self.revived = set()
        self.trackers = [{"id": self._id(), "name": "Bug"}, {"id": self._id(), "name": "Feature"}]
        self.statuses = [
            {"id": self._id(), "name": "New", "is_closed": False},
            {"id": self._id(), "name": "In Progress", "is_closed": False},
            {"id": self._id(), "name": "Closed", "is_closed": True},
        ]
        self.priorities = [
            {"id": self._id(), "name": "Normal", "is_default": True},
            {"id": self._id(), "name": "High", "is_default": False},
        ]
        self.activities = [{"id": self._id(), "name": "Development", "is_default": True}]
        self.roles = [{"id": self._id(), "name": "Manager"}, {"id": self._id(), "name": "Developer"}]
        self.custom_fields = [{
            "id": self._id(), "name": redmine.FIELD_NAME,
            "customized_type": "issue", "field_format": "string",
        }]

    def _id(self):
        self.next_id += 7
        return self.next_id

    def _not_found(self, method, path):
        raise RuntimeError(f"HTTP request failed: {method} {path} -> HTTP 404")

    def _auth(self, username, password):
        if username == "admin" and password == ADMIN_PASSWORD:
            return
        for user in self.users.values():
            if user["login"] == username and password == USER_PASSWORD:
                return
        raise RuntimeError("HTTP request failed: authentication")

    def _header(self, headers, name):
        for key, value in (headers or {}).items():
            if key.lower() == name.lower():
                return value
        return ""

    def _raw(self, method, url, *, body=None, headers=None, username=None, password=None):
        parts = urllib.parse.urlsplit(url)
        path = parts.path
        query = urllib.parse.parse_qs(parts.query)
        if method == "GET" and path == "/login":
            page = b'<form><input type="hidden" name="authenticity_token" value="csrf-token"></form>'
            return 200, [("Set-Cookie", "_redmine_session=start; Path=/")], page
        if method == "POST" and path == "/login":
            form = urllib.parse.parse_qs((body or b"").decode("utf-8"))
            valid = (
                form.get("authenticity_token") == ["csrf-token"]
                and form.get("username") == [redmine.USERS[0][0]]
                and form.get("password") == [USER_PASSWORD]
            )
            if not valid:
                return 200, [], b"login failed"
            return 302, [("Set-Cookie", "_redmine_session=logged-in; Path=/")], b""
        match = re.fullmatch(r"/issues/(\d+)\.json", path)
        if method == "GET" and match:
            issue_id = int(match.group(1))
            if issue_id in self.revived:
                return 200, [], b"{}"
            if issue_id in self.deleted:
                return 404, [], b""
            return 200, [], b"{}"
        if method == "GET" and path.endswith("/issues") and query.get("group_by") == ["status"]:
            return 200, [], b"<html>Record issue</html>"
        if method == "GET":
            cookie = self._header(headers, "Cookie")
            if "_redmine_session=logged-in" not in cookie:
                return 302, [], b""
            return 200, [], b"<html>Record issue</html>"
        return 404, [], b""

    def raw(self, method, url, *, body=None, headers=None, username=None, password=None):
        self.raw_calls.append((method, urllib.parse.urlsplit(url).path))
        return self._raw(method, url, body=body, headers=headers, username=username, password=password)

    def __call__(self, method, url, *, body=None, headers=None, username=None, password=None):
        parts = urllib.parse.urlsplit(url)
        path = parts.path
        query = urllib.parse.parse_qs(parts.query)
        self.calls.append((method, path, query, username))
        self._auth(username, password)
        if path == "/uploads.json" and method == "POST":
            token = f"upload-{self._id()}"
            self.uploads[token] = query.get("filename", [""])[0]
            return {"upload": {"token": token}}
        payload = None
        if body:
            content_type = self._header(headers, "Content-Type")
            if content_type != "application/octet-stream":
                payload = json.loads(body.decode("utf-8"))
        if method == "GET" and path == "/trackers.json":
            return {"trackers": self.trackers}
        if method == "GET" and path == "/issue_statuses.json":
            return {"issue_statuses": self.statuses}
        if method == "GET" and path == "/enumerations/issue_priorities.json":
            return {"issue_priorities": self.priorities}
        if method == "GET" and path == "/enumerations/time_entry_activities.json":
            return {"time_entry_activities": self.activities}
        if method == "GET" and path == "/roles.json":
            return {"roles": self.roles}
        if method == "GET" and path == "/custom_fields.json":
            return {"custom_fields": self.custom_fields}
        if method == "POST" and path == "/users.json":
            data = payload["user"]
            user_id = self._id()
            self.users[user_id] = dict(data)
            self.user_ids.append(user_id)
            return {"user": {"id": user_id, "login": data["login"]}}
        if method == "POST" and path == "/groups.json":
            data = payload["group"]
            group_id = self._id()
            self.groups[group_id] = {
                "name": data["name"], "user_ids": list(data.get("user_ids", [])),
            }
            self.group_id = group_id
            return {"group": {"id": group_id}}
        if method == "POST" and path == "/projects.json":
            data = payload["project"]
            project_id = self._id()
            self.projects[project_id] = dict(data)
            if data["identifier"] == redmine.PROJECT_IDENTIFIER:
                self.project_id = project_id
            else:
                self.subproject_id = project_id
            return {"project": {"id": project_id}}
        match = re.fullmatch(r"/projects/(\d+)/memberships\.json", path)
        if method == "POST" and match:
            return {"membership": {"id": self._id()}}
        match = re.fullmatch(r"/projects/(\d+)/versions\.json", path)
        if method == "POST" and match:
            data = payload["version"]
            version_id = self._id()
            self.versions[version_id] = {"project_id": int(match.group(1)), **data}
            self.version_id = version_id
            return {"version": {"id": version_id}}
        match = re.fullmatch(r"/projects/(\d+)/issue_categories\.json", path)
        if method == "POST" and match:
            data = payload["issue_category"]
            category_id = self._id()
            self.categories[category_id] = {"project_id": int(match.group(1)), **data}
            self.category_id = category_id
            return {"issue_category": {"id": category_id}}
        if method == "POST" and path == "/issues.json":
            data = dict(payload["issue"])
            issue_id = self._id()
            data.update({"id": issue_id, "journals": [], "relations": [], "attachments": []})
            self.issues[issue_id] = data
            self.issue_ids.append(issue_id)
            if data.get("subject") == "Record issue 2":
                self.rich_id = issue_id
            return {"issue": {"id": issue_id}}
        match = re.fullmatch(r"/issues/(\d+)\.json", path)
        if method == "PUT" and match:
            issue_id = int(match.group(1))
            issue = self.issues.get(issue_id)
            if issue is None or issue_id in self.deleted:
                self._not_found(method, path)
            data = payload["issue"]
            for key, value in data.items():
                if key not in ("notes", "uploads"):
                    issue[key] = value
            if data.get("notes"):
                issue["journals"].append({"notes": data["notes"]})
            for upload in data.get("uploads", []):
                token = upload["token"]
                if token in self.uploads:
                    issue["attachments"].append({
                        "id": self._id(), "filename": upload.get("filename", self.uploads[token]),
                    })
            return {}
        match = re.fullmatch(r"/issues/(\d+)/relations\.json", path)
        if method == "POST" and match:
            issue_id = int(match.group(1))
            issue = self.issues.get(issue_id)
            if issue is None or issue_id in self.deleted:
                self._not_found(method, path)
            relation = dict(payload["relation"])
            relation.update({"id": self._id(), "issue_id": issue_id})
            issue["relations"].append(relation)
            return {"relation": relation}
        if method == "POST" and path == "/time_entries.json":
            data = dict(payload["time_entry"])
            entry_id = self._id()
            self.time_entries[entry_id] = data
            self.time_entry_ids.append(entry_id)
            return {"time_entry": {"id": entry_id}}
        match = re.fullmatch(r"/projects/([^/]+)/wiki/([^/]+)\.json", path)
        if method == "PUT" and match:
            key = (urllib.parse.unquote(match.group(1)), urllib.parse.unquote(match.group(2)))
            old = self.wiki.get(key, ("", 0))
            self.wiki[key] = (payload["wiki_page"]["text"], old[1] + 1)
            return {}
        if method == "GET" and path == "/search.json":
            return {"results": [{"id": self._id(), "title": "Record issue"}]}
        if method == "GET" and path == "/issues.json":
            issues = [issue for issue_id, issue in self.issues.items() if issue_id not in self.deleted]
            if query.get("project_id"):
                issues = [i for i in issues if str(i.get("project_id")) == query["project_id"][0]]
            if query.get("status_id") and query["status_id"][0] != "*":
                issues = [i for i in issues if str(i.get("status_id")) == query["status_id"][0]]
            if query.get("assigned_to_id"):
                issues = [i for i in issues if str(i.get("assigned_to_id")) == query["assigned_to_id"][0]]
            for key, values in query.items():
                if not key.startswith("cf_"):
                    continue
                field_id = key[3:]
                issues = [
                    i for i in issues
                    if any(str(cf.get("id")) == field_id and str(cf.get("value")) == values[0]
                           for cf in i.get("custom_fields", []))
                ]
            offset = int(query.get("offset", ["0"])[0])
            limit = int(query.get("limit", ["25"])[0])
            selected = issues[offset:offset + limit]
            return {
                "issues": [{"id": i["id"], "subject": i.get("subject")} for i in selected],
                "total_count": len(issues), "offset": offset, "limit": limit,
            }
        match = re.fullmatch(r"/issues/(\d+)\.json", path)
        if method == "GET" and match:
            issue_id = int(match.group(1))
            issue = self.issues.get(issue_id)
            if issue is None or issue_id in self.deleted:
                self._not_found(method, path)
            result = {key: value for key, value in issue.items() if key not in ("journals", "relations", "attachments")}
            include = query.get("include", [""])[0].split(",")
            if "journals" in include:
                result["journals"] = issue["journals"]
            if "relations" in include:
                result["relations"] = issue["relations"]
            if "attachments" in include:
                result["attachments"] = issue["attachments"]
            return {"issue": result}
        match = re.fullmatch(r"/projects/(\d+)\.json", path)
        if method == "GET" and match:
            project_id = int(match.group(1))
            project = self.projects.get(project_id)
            if project is None:
                self._not_found(method, path)
            result = {"id": project_id, **project}
            if project.get("parent_id"):
                result["parent"] = {"id": project["parent_id"]}
            return {"project": result}
        match = re.fullmatch(r"/users/(\d+)\.json", path)
        if method == "GET" and match:
            user_id = int(match.group(1))
            user = self.users.get(user_id)
            if user is None:
                self._not_found(method, path)
            return {"user": {"id": user_id, "login": user["login"]}}
        match = re.fullmatch(r"/groups/(\d+)\.json", path)
        if method == "GET" and match:
            group_id = int(match.group(1))
            group = self.groups.get(group_id)
            if group is None:
                self._not_found(method, path)
            return {"group": {
                "id": group_id, "name": group["name"],
                "users": [{"id": user_id} for user_id in group["user_ids"]],
            }}
        match = re.fullmatch(r"/versions/(\d+)\.json", path)
        if method == "GET" and match:
            version_id = int(match.group(1))
            version = self.versions.get(version_id)
            if version is None:
                self._not_found(method, path)
            return {"version": {"id": version_id, "name": version["name"]}}
        match = re.fullmatch(r"/issue_categories/(\d+)\.json", path)
        if method == "GET" and match:
            category_id = int(match.group(1))
            category = self.categories.get(category_id)
            if category is None:
                self._not_found(method, path)
            return {"issue_category": {"id": category_id, "name": category["name"]}}
        if method == "GET" and path == "/time_entries.json":
            entries = [{"id": entry_id, **entry} for entry_id, entry in self.time_entries.items()]
            return {"time_entries": entries, "total_count": len(entries), "offset": 0, "limit": 100}
        match = re.fullmatch(r"/projects/([^/]+)/wiki/([^/]+)\.json", path)
        if method == "GET" and match:
            key = (urllib.parse.unquote(match.group(1)), urllib.parse.unquote(match.group(2)))
            if key not in self.wiki:
                self._not_found(method, path)
            text, version = self.wiki[key]
            return {"wiki_page": {"title": key[1], "text": text, "version": version}}
        match = re.fullmatch(r"/issues/(\d+)\.json", path)
        if method == "DELETE" and match:
            issue_id = int(match.group(1))
            if issue_id not in self.issues:
                self._not_found(method, path)
            self.deleted.add(issue_id)
            self.deleted_id = issue_id
            return {}
        raise RuntimeError(f"unexpected Redmine request: {method} {path}")

    def lose(self, kind):
        if kind == "project":
            self.projects.pop(self.project_id)
        elif kind == "subproject":
            self.projects.pop(self.subproject_id)
        elif kind == "user":
            self.users.pop(self.user_ids[0])
        elif kind == "group":
            self.groups[self.group_id]["user_ids"] = []
        elif kind == "version":
            self.versions.pop(self.version_id)
        elif kind == "category":
            self.categories.pop(self.category_id)
        elif kind == "issues":
            self.issues.pop(self.issue_ids[4])
        elif kind == "notes":
            self.issues[self.rich_id]["journals"] = []
        elif kind == "relations":
            self.issues[self.rich_id]["relations"] = []
        elif kind == "attachment":
            self.issues[self.rich_id]["attachments"] = []
        elif kind == "time_entry":
            self.time_entries.pop(self.time_entry_ids[0])
        elif kind == "wiki":
            self.wiki[(redmine.PROJECT_IDENTIFIER, redmine.WIKI_TITLE)] = (redmine.WIKI_FIRST, 1)
        elif kind == "deleted":
            self.revived.add(self.deleted_id)
        else:
            raise ValueError(kind)


class RedmineCommandTests(unittest.TestCase):
    def test_server_command_has_digest_loopback_and_no_passwords(self):
        args = redmine.redmine_server_command("redmine-test", 25432, 18080)
        self.assertIn(IMAGE, args)
        self.assertIn("--rm", args)
        self.assertEqual(_token(args, "--pull"), "never")
        self.assertEqual(_token(args, "-b"), "127.0.0.1")
        self.assertEqual(_token(args, "-p"), "18080")
        self.assertIn("REDMINE_DB_POSTGRES=127.0.0.1", args)
        self.assertIn("REDMINE_DB_PORT=25432", args)
        self.assertIn("REDMINE_DB_USERNAME=postgres", args)
        self.assertIn(f"REDMINE_DB_DATABASE={record.DATABASE}", args)
        self.assertIn("PGSSLMODE=disable", args)
        self.assertIn("PGGSSENCMODE=disable", args)
        self.assertIn("REDMINE_DB_PASSWORD", args)
        self.assertIn("REDMINE_SECRET_KEY_BASE", args)
        joined = " ".join(args)
        self.assertNotIn("db-secret", joined)
        self.assertNotIn("admin-secret", joined)
        self.assertNotIn("REDMINE_ADMIN_PASSWORD", joined)
        env = redmine.redmine_server_env("db-secret", "key-secret")
        self.assertEqual(env.get("REDMINE_DB_PASSWORD"), "db-secret")
        self.assertEqual(env.get("REDMINE_SECRET_KEY_BASE"), "key-secret")
        runner = redmine.redmine_runner_command("redmine-test")
        self.assertIn("REDMINE_ADMIN_PASSWORD", runner)
        self.assertNotIn("admin-secret", " ".join(runner))

    def test_configure_passes_secrets_in_environment(self):
        with mock.patch.object(record, "_command") as command:
            redmine.configure_redmine("redmine-test", "admin-secret", "key-secret")
        calls = command.call_args_list
        self.assertEqual(len(calls), 2)
        self.assertEqual(
            calls[0].kwargs.get("env"), {"SECRET_KEY_BASE": "key-secret"},
        )
        self.assertEqual(calls[1].kwargs.get("env"), {
            "SECRET_KEY_BASE": "key-secret",
            "REDMINE_ADMIN_PASSWORD": "admin-secret",
        })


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
        self.assertTrue(redmine._listens_on_loopback_only(18080, loopback, ""))
        self.assertFalse(redmine._listens_on_loopback_only(18080, wildcard, ""))
        self.assertFalse(redmine._listens_on_loopback_only(18080, header + "\n", ipv6_wildcard))
        self.assertFalse(redmine._listens_on_loopback_only(18080, header + "\n", ""))
        self.assertFalse(redmine._listens_on_loopback_only(18080, both, ""))


class RedmineExerciseTests(unittest.TestCase):
    def exercised(self):
        fake = FakeRedmine()
        with mock.patch.object(redmine, "_raw_request", side_effect=fake.raw):
            created = redmine.exercise_redmine(
                BASE, fake, admin_password=ADMIN_PASSWORD, password=USER_PASSWORD,
            )
            redmine._verify_redmine(
                BASE, fake, admin_password=ADMIN_PASSWORD, created=created,
            )
        return fake, created

    def test_fake_goes_through_exercise_and_verify_with_nonfixed_ids(self):
        fake, created = self.exercised()
        ids = [
            created["project"], created["subproject"], *created["users"],
            created["group"], created["version"], created["category"],
            *created["issues"], created["deleted_issue"], *created["time_entries"],
            created["custom_field"],
        ]
        self.assertTrue(ids)
        self.assertTrue(all(value > 100 for value in ids))
        self.assertTrue(any(
            method == "PUT" and path == f"/issues/{created['rich_issue']}.json"
            and username == redmine.USERS[0][0]
            for method, path, _, username in fake.calls
        ))
        self.assertTrue({
            ("GET", "/login"), ("POST", "/login"),
            ("GET", f"/issues/{created['rich_issue']}"),
            ("GET", f"/projects/{redmine.PROJECT_IDENTIFIER}/issues"),
            ("GET", f"/projects/{redmine.PROJECT_IDENTIFIER}/roadmap"),
            ("GET", f"/projects/{redmine.PROJECT_IDENTIFIER}/issues/calendar"),
            ("GET", f"/projects/{redmine.PROJECT_IDENTIFIER}/issues/gantt"),
            ("GET", f"/projects/{redmine.PROJECT_IDENTIFIER}/activity"),
            ("GET", f"/issues/{created['deleted_issue']}.json"),
        } <= set(fake.raw_calls))

    def test_verify_fails_when_each_kind_is_lost(self):
        kinds = [
            "project", "subproject", "user", "group", "version", "category",
            "issues", "notes", "relations", "attachment", "time_entry", "wiki", "deleted",
        ]
        for kind in kinds:
            with self.subTest(kind=kind):
                fake, created = self.exercised()
                fake.lose(kind)
                with mock.patch.object(redmine, "_raw_request", side_effect=fake.raw):
                    with self.assertRaises(RuntimeError):
                        redmine._verify_redmine(
                            BASE, fake, admin_password=ADMIN_PASSWORD, created=created,
                        )


class RedmineServerTests(unittest.TestCase):
    def test_failing_wait_still_stops_container(self):
        with mock.patch.object(record, "_command"), mock.patch.object(
            redmine, "_wait_redmine", side_effect=RuntimeError("not ready"),
        ), mock.patch.object(record, "_stop_container") as stop, mock.patch.object(
            record, "_free_port", return_value=18080,
        ):
            with self.assertRaises(RuntimeError):
                with redmine.redmine_server(25432, "db-pw", "key"):
                    pass
        stop.assert_called_once()
        self.assertTrue(stop.call_args.args[0].startswith("tenax-apps-redmine-"))


class RedmineSubcommandTests(unittest.TestCase):
    def test_record_main_calls_redmine_driver(self):
        with mock.patch.object(redmine, "record_redmine") as driver:
            status = record.main(["redmine", "--out", "out.wire.gz"])
        self.assertEqual(status, 0)
        driver.assert_called_once_with("out.wire.gz")


if __name__ == "__main__":
    unittest.main()
