import base64
import http.client
import json
import re
import secrets
import tempfile
import time
import urllib.parse
import uuid
from contextlib import contextmanager
from pathlib import Path

import record
from record import capture_proxy, http_request, postgres_server

REDMINE_IMAGE = (
    "redmine@sha256:"
    "2685256daeb2d44719ea85312ff86862735459d36137a0e35ef32bfab5f8d128"
)
REDMINE_TIMEOUT = 300
ADMIN_LOGIN = "admin"
PROJECT_IDENTIFIER = "record-project"
PROJECT_NAME = "Record project"
SUBPROJECT_IDENTIFIER = "record-subproject"
SUBPROJECT_NAME = "Record subproject"
GROUP_NAME = "Record group"
VERSION_NAME = "Record version"
CATEGORY_NAME = "Record category"
FIELD_NAME = "Record field"
FIELD_VALUE = "Record custom value"
WIKI_TITLE = "Record_wiki"
WIKI_FIRST = "Record wiki first"
WIKI_SECOND = "Record wiki second"
ATTACHMENT_NAME = "record.txt"
ATTACHMENT_BODY = b"Record attachment\n"
NOTE_ADMIN = "Record admin note"
NOTE_USER = "Record user note"
TIME_ONE = "Record time one"
TIME_TWO = "Record time two"
USERS = [
    ("record-user-one", "Record", "User One"),
    ("record-user-two", "Record", "User Two"),
]
RUNNER_TEXT = (
    "Setting.rest_api_enabled = '1'; "
    "password = ENV.fetch('REDMINE_ADMIN_PASSWORD'); "
    "admin = User.find_by_login('admin'); "
    "admin.password = password; "
    "admin.password_confirmation = password; "
    "admin.must_change_passwd = false; "
    "admin.save!; "
    "field = IssueCustomField.new; "
    f"field.name = '{FIELD_NAME}'; "
    "field.field_format = 'string'; "
    "field.is_for_all = true; "
    "field.is_filter = true; "
    "field.tracker_ids = Tracker.pluck(:id); "
    "field.save!"
)


def _need(condition, message):
    if not condition:
        raise RuntimeError(message)


def redmine_server_command(name, proxy_port, port):
    return [
        "docker", "run", "--pull", "never", "--rm", "--detach",
        "--network", "host", "--name", name,
        "--env", "REDMINE_DB_POSTGRES=127.0.0.1",
        "--env", f"REDMINE_DB_PORT={proxy_port}",
        "--env", "REDMINE_DB_USERNAME=postgres",
        "--env", "REDMINE_DB_PASSWORD",
        "--env", f"REDMINE_DB_DATABASE={record.DATABASE}",
        "--env", "PGSSLMODE=disable",
        "--env", "PGGSSENCMODE=disable",
        "--env", "REDMINE_SECRET_KEY_BASE",
        REDMINE_IMAGE,
        "rails", "server", "-b", "127.0.0.1", "-p", str(port),
    ]


def redmine_server_env(database_password, secret_key_base):
    return {
        "REDMINE_DB_PASSWORD": database_password,
        "REDMINE_SECRET_KEY_BASE": secret_key_base,
    }


def redmine_rake_command(name):
    return [
        "docker", "exec", "--user", "redmine",
        "--env", "SECRET_KEY_BASE",
        "--env", "REDMINE_LANG=en",
        name, "rake", "redmine:load_default_data",
    ]


def redmine_runner_command(name):
    return [
        "docker", "exec", "--user", "redmine",
        "--env", "SECRET_KEY_BASE",
        "--env", "REDMINE_ADMIN_PASSWORD",
        name, "rails", "runner", RUNNER_TEXT,
    ]


def configure_redmine(name, admin_password, secret_key_base):
    record._command(
        redmine_rake_command(name),
        timeout=record.START_TIMEOUT,
        env={"SECRET_KEY_BASE": secret_key_base},
    )
    record._command(
        redmine_runner_command(name),
        timeout=record.START_TIMEOUT,
        env={
            "SECRET_KEY_BASE": secret_key_base,
            "REDMINE_ADMIN_PASSWORD": admin_password,
        },
    )


def _wait_redmine(port, name):
    deadline = time.monotonic() + REDMINE_TIMEOUT
    while time.monotonic() < deadline:
        if not record._container_running(name):
            raise RuntimeError("Redmine stopped before becoming ready")
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
        try:
            connection.request("GET", "/login")
            response = connection.getresponse()
            response.read()
            if response.status == 200:
                return
        except (http.client.HTTPException, OSError):
            pass
        finally:
            connection.close()
        time.sleep(0.5)
    raise RuntimeError("Redmine did not become ready")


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


def _require_loopback(port):
    try:
        tcp = Path("/proc/net/tcp").read_text()
        tcp6 = Path("/proc/net/tcp6").read_text()
    except OSError:
        raise RuntimeError("Redmine listening addresses could not be read") from None
    _need(
        _listens_on_loopback_only(port, tcp, tcp6),
        "Redmine is not listening only on 127.0.0.1",
    )


@contextmanager
def redmine_server(proxy_port, database_password, secret_key_base):
    name = f"tenax-apps-redmine-{uuid.uuid4().hex[:12]}"
    port = record._free_port()
    started = False
    try:
        record._command(
            redmine_server_command(name, proxy_port, port),
            timeout=record.START_TIMEOUT,
            env=redmine_server_env(database_password, secret_key_base),
        )
        started = True
        _wait_redmine(port, name)
        _require_loopback(port)

        def restart():
            record._command(
                ["docker", "restart", "--time", "10", name],
                timeout=record.START_TIMEOUT,
            )
            _wait_redmine(port, name)
            _require_loopback(port)

        yield f"http://127.0.0.1:{port}", name, restart
    finally:
        if started:
            record._stop_container(name)


def _api(base, request, admin_password):
    def call(method, path, payload=None, *, username=ADMIN_LOGIN, password=None):
        return request(
            method,
            base + path,
            body=None if payload is None else json.dumps(payload).encode("utf-8"),
            headers={} if payload is None else {"Content-Type": "application/json"},
            username=username,
            password=admin_password if password is None else password,
        )

    return call


def _created_id(data, key, what):
    item = data.get(key) if isinstance(data, dict) else None
    _need(isinstance(item, dict) and item.get("id"),
          f"Redmine {what} returned no id")
    return item["id"]


def _items(data, key, what):
    items = data.get(key) if isinstance(data, dict) else None
    _need(isinstance(items, list) and items,
          f"Redmine {what} returned no results")
    return items


def _ids(items, what):
    values = [
        item.get("id")
        for item in items
        if isinstance(item, dict) and item.get("id")
    ]
    _need(values, f"Redmine {what} returned no ids")
    return values


def _find_id(items, field, value, what):
    found = next(
        (
            item.get("id")
            for item in items
            if isinstance(item, dict)
            and item.get(field) == value
            and item.get("id")
        ),
        None,
    )
    _need(found, f"Redmine {what} did not match")
    return found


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


def _remember_cookies(headers, jar):
    for name, value in headers:
        if name.lower() != "set-cookie":
            continue
        pair = value.split(";", 1)[0]
        if "=" in pair:
            key, cookie_value = pair.split("=", 1)
            jar[key] = cookie_value


def _cookie_header(jar):
    return "; ".join(f"{key}={value}" for key, value in jar.items())


def _authenticity_token(body):
    text = body.decode("utf-8", "replace")
    for pattern in (
        r'name=["\']authenticity_token["\'][^>]*value=["\']([^"\']+)',
        r'value=["\']([^"\']+)["\'][^>]*name=["\']authenticity_token["\']',
    ):
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(1)
    raise RuntimeError("Redmine login form has no authenticity token")


def _html_session(base, login, password):
    status, headers, body = _raw_request("GET", base + "/login")
    _need(status == 200, "Redmine login page failed")
    jar = {}
    _remember_cookies(headers, jar)
    form = urllib.parse.urlencode({
        "authenticity_token": _authenticity_token(body),
        "username": login,
        "password": password,
    }).encode("utf-8")
    request_headers = {"Content-Type": "application/x-www-form-urlencoded"}
    if jar:
        request_headers["Cookie"] = _cookie_header(jar)
    status, headers, _ = _raw_request(
        "POST", base + "/login", body=form, headers=request_headers
    )
    _remember_cookies(headers, jar)
    _need(status in (301, 302, 303), "Redmine login failed")
    return jar


def _html_page(base, path, jar):
    headers = {"Cookie": _cookie_header(jar)} if jar else {}
    status, _, _ = _raw_request("GET", base + path, headers=headers)
    _need(status == 200, f"Redmine page failed: {path}")


def _read_redmine_lists(api, created):
    trackers = _items(api("GET", "/trackers.json"), "trackers", "trackers")
    tracker_ids = _ids(trackers, "trackers")
    statuses = _items(
        api("GET", "/issue_statuses.json"),
        "issue_statuses", "issue statuses",
    )
    open_statuses = [
        item for item in statuses
        if isinstance(item, dict) and not item.get("is_closed")
    ]
    status_ids = _ids(open_statuses or statuses, "open issue statuses")
    _need(len(status_ids) >= 2, "Redmine has too few open issue statuses")
    priorities = _items(
        api("GET", "/enumerations/issue_priorities.json"),
        "issue_priorities", "issue priorities",
    )
    priority_ids = _ids(priorities, "issue priorities")
    activities = _items(
        api("GET", "/enumerations/time_entry_activities.json"),
        "time_entry_activities", "time entry activities",
    )
    activity_id = _ids(activities, "time entry activities")[0]
    roles = _items(api("GET", "/roles.json"), "roles", "roles")
    role_id = next(
        (
            item.get("id")
            for item in roles
            if isinstance(item, dict)
            and item.get("name") in ("Manager", "Developer")
            and item.get("id")
        ),
        None,
    )
    if role_id is None:
        role_id = _ids(roles, "roles")[0]
    custom_fields = _items(
        api("GET", "/custom_fields.json"),
        "custom_fields", "custom fields",
    )
    field_id = _find_id(custom_fields, "name", FIELD_NAME, "custom field")
    created["custom_field"] = field_id
    return tracker_ids, status_ids, priority_ids, activity_id, role_id


def _create_redmine_people(api, created, password):
    user_ids = []
    for login, firstname, lastname in USERS:
        data = api("POST", "/users.json", {
            "user": {
                "login": login,
                "firstname": firstname,
                "lastname": lastname,
                "mail": f"{login}@example.invalid",
                "password": password,
                "must_change_passwd": False,
                "mail_notification": "none",
                "send_information": False,
            }
        })
        user_ids.append(_created_id(data, "user", "user creation"))
    group_id = _created_id(
        api("POST", "/groups.json", {
            "group": {"name": GROUP_NAME, "user_ids": user_ids}
        }),
        "group", "group creation",
    )
    created["users"] = user_ids
    created["group"] = group_id


def _create_redmine_project(api, created, tracker_ids, role_id):
    field_id = created["custom_field"]
    project = {
        "name": PROJECT_NAME,
        "identifier": PROJECT_IDENTIFIER,
        "description": "Record project description",
        "is_public": True,
        "tracker_ids": tracker_ids,
        "enabled_module_names": [
            "issue_tracking", "time_tracking", "wiki", "calendar", "gantt",
        ],
        "issue_custom_field_ids": [field_id],
    }
    project_id = _created_id(
        api("POST", "/projects.json", {"project": project}),
        "project", "project creation",
    )
    subproject = dict(
        project,
        name=SUBPROJECT_NAME,
        identifier=SUBPROJECT_IDENTIFIER,
        description="Record subproject description",
        parent_id=project_id,
        inherit_members=True,
    )
    subproject_id = _created_id(
        api("POST", "/projects.json", {"project": subproject}),
        "project", "subproject creation",
    )
    for member_id in (created["users"][0], created["group"]):
        api(
            "POST",
            f"/projects/{project_id}/memberships.json",
            {"membership": {
                "user_id": member_id,
                "role_ids": [role_id],
            }},
        )
    version_id = _created_id(
        api(
            "POST",
            f"/projects/{project_id}/versions.json",
            {"version": {
                "name": VERSION_NAME,
                "status": "open",
                "sharing": "none",
                "description": "Record version",
            }},
        ),
        "version", "version creation",
    )
    category_id = _created_id(
        api(
            "POST",
            f"/projects/{project_id}/issue_categories.json",
            {"issue_category": {
                "name": CATEGORY_NAME,
                "assigned_to_id": created["users"][0],
            }},
        ),
        "issue_category", "category creation",
    )
    created["project"] = project_id
    created["subproject"] = subproject_id
    created["version"] = version_id
    created["category"] = category_id


def _create_redmine_issues(api, base, request, created, *,
                           admin_password, password, tracker_ids,
                           status_ids, priority_ids):
    project_id = created["project"]
    field_id = created["custom_field"]
    issue_ids = []
    for number in range(1, 11):
        fields = {
            "project_id": project_id,
            "tracker_id": tracker_ids[0],
            "status_id": status_ids[0],
            "priority_id": priority_ids[0],
            "subject": f"Record issue {number}",
            "description": f"Record issue description {number}",
        }
        if number in (2, 4):
            fields.update({
                "parent_issue_id": issue_ids[0],
                "fixed_version_id": created["version"],
                "category_id": created["category"],
                "assigned_to_id": (
                    created["users"][0] if number == 2
                    else created["users"][1]
                ),
                "custom_fields": [{"id": field_id, "value": FIELD_VALUE}],
            })
        issue_ids.append(
            _created_id(
                api("POST", "/issues.json", {"issue": fields}),
                "issue", "issue creation",
            )
        )
    rich_id = issue_ids[1]
    upload = request(
        "POST",
        f"{base}/uploads.json?"
        f"{urllib.parse.urlencode({'filename': ATTACHMENT_NAME})}",
        body=ATTACHMENT_BODY,
        headers={"Content-Type": "application/octet-stream"},
        username=ADMIN_LOGIN,
        password=admin_password,
    )
    token = (
        upload.get("upload", {}).get("token")
        if isinstance(upload, dict) else None
    )
    _need(token, "Redmine upload returned no token")
    api("PUT", f"/issues/{rich_id}.json", {
        "issue": {
            "status_id": status_ids[1],
            "priority_id": priority_ids[-1],
            "notes": NOTE_ADMIN,
            "uploads": [{"token": token, "filename": ATTACHMENT_NAME}],
        }
    })
    api(
        "PUT",
        f"/issues/{rich_id}.json",
        {"issue": {
            "assigned_to_id": created["users"][0],
            "priority_id": priority_ids[0],
            "notes": NOTE_USER,
        }},
        username=USERS[0][0],
        password=password,
    )
    for relation_type, target in (
        ("relates", issue_ids[2]),
        ("blocks", issue_ids[3]),
    ):
        api(
            "POST",
            f"/issues/{rich_id}/relations.json",
            {"relation": {
                "issue_to_id": target,
                "relation_type": relation_type,
            }},
        )
    created["issues"] = issue_ids
    created["rich_issue"] = rich_id


def _create_redmine_time_and_wiki(api, created, activity_id):
    rich_id = created["rich_issue"]
    time_entry_ids = []
    for issue_id, hours, comment in (
        (rich_id, 1.5, TIME_ONE),
        (created["issues"][2], 2.5, TIME_TWO),
    ):
        data = api("POST", "/time_entries.json", {
            "time_entry": {
                "issue_id": issue_id,
                "spent_on": "2026-01-02",
                "hours": hours,
                "activity_id": activity_id,
                "comments": comment,
            }
        })
        time_entry_ids.append(
            _created_id(data, "time_entry", "time entry creation")
        )
    wiki_path = (
        f"/projects/{PROJECT_IDENTIFIER}/wiki/{WIKI_TITLE}.json"
    )
    api("PUT", wiki_path, {
        "wiki_page": {
            "text": WIKI_FIRST,
            "comments": "Record wiki create",
        }
    })
    api("PUT", wiki_path, {
        "wiki_page": {
            "text": WIKI_SECOND,
            "comments": "Record wiki update",
        }
    })
    results = api(
        "GET",
        "/search.json?"
        + urllib.parse.urlencode({
            "q": "Record issue",
            "issues": "1",
            "wiki_pages": "1",
        }),
    )
    _need(
        isinstance(results, dict) and results.get("results"),
        "Redmine search returned no results",
    )
    created["time_entries"] = time_entry_ids


def _check_redmine_issue_lists(api, created, status_id):
    project_id = created["project"]
    user_id = created["users"][0]
    field_id = created["custom_field"]
    for query in (
        {
            "project_id": project_id,
            "status_id": status_id,
            "limit": 100,
        },
        {
            "project_id": project_id,
            "assigned_to_id": user_id,
            "limit": 100,
        },
        {
            "project_id": project_id,
            f"cf_{field_id}": FIELD_VALUE,
            "limit": 100,
        },
        {
            "project_id": project_id,
            "sort": "priority:desc,updated_on",
            "offset": 2,
            "limit": 3,
        },
    ):
        data = api(
            "GET",
            "/issues.json?" + urllib.parse.urlencode(query),
        )
        _need(
            isinstance(data, dict)
            and isinstance(data.get("issues"), list)
            and int(data.get("total_count", 0)) > 0,
            "Redmine issue list failed",
        )


def _check_redmine_pages(base, created, password):
    status, _, body = _raw_request(
        "GET",
        f"{base}/projects/{PROJECT_IDENTIFIER}/issues"
        "?set_filter=1&group_by=status",
    )
    _need(
        status == 200 and b"Record issue" in body,
        "Redmine grouped issue list failed",
    )
    jar = _html_session(base, USERS[0][0], password)
    rich_id = created["rich_issue"]
    for path in (
        f"/projects/{PROJECT_IDENTIFIER}/issues",
        f"/issues/{rich_id}",
        f"/projects/{PROJECT_IDENTIFIER}/roadmap",
        f"/projects/{PROJECT_IDENTIFIER}/issues/calendar",
        f"/projects/{PROJECT_IDENTIFIER}/issues/gantt",
        f"/projects/{PROJECT_IDENTIFIER}/activity",
    ):
        _html_page(base, path, jar)


def _delete_redmine_issue(api, created):
    deleted_id = created["issues"][-1]
    api("DELETE", f"/issues/{deleted_id}.json")
    created["deleted_issue"] = deleted_id


def exercise_redmine(base_url, request, *, admin_password, password):
    base = base_url.rstrip("/")
    api = _api(base, request, admin_password)
    created = {}
    tracker_ids, status_ids, priority_ids, activity_id, role_id = (
        _read_redmine_lists(api, created)
    )
    _create_redmine_people(api, created, password)
    _create_redmine_project(api, created, tracker_ids, role_id)
    _create_redmine_issues(
        api, base, request, created,
        admin_password=admin_password,
        password=password,
        tracker_ids=tracker_ids,
        status_ids=status_ids,
        priority_ids=priority_ids,
    )
    _create_redmine_time_and_wiki(api, created, activity_id)
    _check_redmine_issue_lists(api, created, status_ids[0])
    _check_redmine_pages(base, created, password)
    _delete_redmine_issue(api, created)
    return created


def _verify_redmine(base_url, request, *, admin_password, created):
    base = base_url.rstrip("/")
    api = _api(base, request, admin_password)
    project = api("GET", f"/projects/{created['project']}.json")
    _need(
        isinstance(project, dict)
        and project.get("project", {}).get("identifier")
        == PROJECT_IDENTIFIER,
        "Redmine project did not survive restart",
    )
    subproject = api("GET", f"/projects/{created['subproject']}.json")
    sub_data = (
        subproject.get("project", {})
        if isinstance(subproject, dict) else {}
    )
    _need(
        sub_data.get("identifier") == SUBPROJECT_IDENTIFIER
        and sub_data.get("parent", {}).get("id") == created["project"],
        "Redmine subproject did not survive restart",
    )
    for user_id, (login, _, _) in zip(created["users"], USERS):
        data = api("GET", f"/users/{user_id}.json")
        _need(
            isinstance(data, dict)
            and data.get("user", {}).get("login") == login,
            "Redmine user did not survive restart",
        )
    group_data = api("GET", f"/groups/{created['group']}.json?include=users")
    group = group_data.get("group", {}) if isinstance(group_data, dict) else {}
    members = {
        item.get("id")
        for item in group.get("users", [])
        if isinstance(item, dict)
    }
    _need(
        group.get("name") == GROUP_NAME
        and set(created["users"]) <= members,
        "Redmine group did not survive restart",
    )
    version = api("GET", f"/versions/{created['version']}.json")
    _need(
        isinstance(version, dict)
        and version.get("version", {}).get("name") == VERSION_NAME,
        "Redmine version did not survive restart",
    )
    category = api(
        "GET", f"/issue_categories/{created['category']}.json"
    )
    _need(
        isinstance(category, dict)
        and category.get("issue_category", {}).get("name") == CATEGORY_NAME,
        "Redmine issue category did not survive restart",
    )
    issues = api(
        "GET",
        "/issues.json?"
        + urllib.parse.urlencode({
            "project_id": created["project"],
            "status_id": "*",
            "limit": 100,
        }),
    )
    _need(
        isinstance(issues, dict)
        and issues.get("total_count") == len(created["issues"]) - 1,
        "Redmine issue count did not survive restart",
    )
    detail = api(
        "GET",
        f"/issues/{created['rich_issue']}.json"
        "?include=journals,relations,attachments",
    )
    issue = detail.get("issue", {}) if isinstance(detail, dict) else {}
    notes = {
        item.get("notes")
        for item in issue.get("journals", [])
        if isinstance(item, dict)
    }
    _need(
        {NOTE_ADMIN, NOTE_USER} <= notes,
        "Redmine issue notes did not survive restart",
    )
    relations = {
        (item.get("issue_to_id"), item.get("relation_type"))
        for item in issue.get("relations", [])
        if isinstance(item, dict)
    }
    _need(
        {
            (created["issues"][2], "relates"),
            (created["issues"][3], "blocks"),
        } <= relations,
        "Redmine issue relations did not survive restart",
    )
    attachments = {
        item.get("filename")
        for item in issue.get("attachments", [])
        if isinstance(item, dict)
    }
    _need(
        ATTACHMENT_NAME in attachments,
        "Redmine issue attachment did not survive restart",
    )
    time_data = api(
        "GET",
        "/time_entries.json?"
        + urllib.parse.urlencode({
            "project_id": created["project"],
            "limit": 100,
        }),
    )
    entries = (
        time_data.get("time_entries", [])
        if isinstance(time_data, dict) else []
    )
    by_id = {
        item.get("id"): item
        for item in entries
        if isinstance(item, dict)
    }
    for entry_id, comment in zip(
        created["time_entries"], (TIME_ONE, TIME_TWO)
    ):
        _need(
            by_id.get(entry_id, {}).get("comments") == comment,
            "Redmine time entry did not survive restart",
        )
    wiki = api(
        "GET",
        f"/projects/{PROJECT_IDENTIFIER}/wiki/{WIKI_TITLE}.json",
    )
    _need(
        isinstance(wiki, dict)
        and wiki.get("wiki_page", {}).get("text") == WIKI_SECOND,
        "Redmine wiki page did not survive restart",
    )
    status, _, _ = _raw_request(
        "GET",
        f"{base}/issues/{created['deleted_issue']}.json",
        username=ADMIN_LOGIN,
        password=admin_password,
    )
    _need(status == 404, "Redmine deleted issue still exists")


def record_redmine(out_path, *, request=None, exercise=None):
    request = request or http_request
    exercise = exercise or exercise_redmine
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(
        prefix="tenax-apps-", dir=out_path.parent
    ) as temp:
        work_dir = Path(temp)
        database_password = secrets.token_hex(16)
        secret_key_base = secrets.token_hex(32)
        admin_password = secrets.token_hex(16)
        user_password = secrets.token_hex(16)
        stop_path = work_dir / "capture.stop"
        wire_path = work_dir / "capture.wire"
        with postgres_server(database_password) as postgres_port:
            with capture_proxy(
                postgres_port, stop_path, wire_path
            ) as proxy_port:
                with redmine_server(
                    proxy_port, database_password, secret_key_base
                ) as (base_url, name, restart):
                    configure_redmine(
                        name, admin_password, secret_key_base
                    )
                    created = exercise(
                        base_url,
                        request,
                        admin_password=admin_password,
                        password=user_password,
                    )
                    restart()
                    _verify_redmine(
                        base_url,
                        request,
                        admin_password=admin_password,
                        created=created,
                    )
        record._save_recording(out_path, wire_path, work_dir)
