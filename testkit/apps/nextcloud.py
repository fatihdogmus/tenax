import json
import secrets
import tempfile
import time
import urllib.parse
import uuid
import xml.etree.ElementTree as ET
from contextlib import contextmanager
from pathlib import Path

import record
from record import capture_proxy, postgres_server

NEXTCLOUD_IMAGE = (
    "nextcloud@sha256:"
    "83198f8963964ecc32e373af91b18f3b19600c51afd9d3ec908d52099c22def8"
)
NEXTCLOUD_TIMEOUT = 300
NEXTCLOUD_DB_USER = "nextcloud"
ADMIN_USER = "record-admin"
ADMIN_EMAIL = "record-admin@example.invalid"
USER_ONE = "record-user-one"
USER_TWO = "record-user-two"
USER_ONE_NAME = "Record User One"
USER_TWO_NAME = "Record User Two"
GROUP = "record-group"
FOLDER = "record-folder"
ARCHIVE = "record-archive"
MAIN_FILE = "record-file.txt"
MOVE_SOURCE = "record-move.txt"
MOVED_FILE = "record-moved.txt"
COPY_FILE = "record-copy.txt"
TRASH_FILE = "record-trash.txt"
FILE_FIRST = b"Record file first\n"
FILE_SECOND = b"Record file second\n"
MOVE_CONTENT = b"Record move file\n"
TRASH_CONTENT = b"Record trash file\n"
OLDER_MTIME = "1700000000"
NEWER_MTIME = "1700000100"
TAG_NAME = "Record tag"
CALENDAR = "record-calendar"
CALENDAR_NAME = "Record calendar"
EVENT_FILE = "record-event.ics"
EVENT_SUMMARY = "Record event"
ADDRESSBOOK = "record-addressbook"
ADDRESSBOOK_NAME = "Record address book"
CONTACT_FILE = "record-contact.vcf"
CONTACT_NAME = "Record Contact"
CONTACT_EMAIL = "record-contact@example.invalid"
SEARCH_TERM = "record-file"
DAV = "DAV:"
OC = "http://owncloud.org/ns"
NC = "http://nextcloud.org/ns"
CALDAV = "urn:ietf:params:xml:ns:caldav"
CARDDAV = "urn:ietf:params:xml:ns:carddav"


def _need(condition, message):
    if not condition:
        raise RuntimeError(message)


def nextcloud_apache_ports(port):
    return f"Listen 127.0.0.1:{port}\n"


def nextcloud_apache_site(port):
    return (
        f"<VirtualHost 127.0.0.1:{port}>\n"
        "    DocumentRoot /var/www/html\n"
        "</VirtualHost>\n"
    )


def nextcloud_config_php():
    return (
        "<?php\n"
        "$CONFIG = array(\n"
        "    'has_internet_connection' => false,\n"
        "    'appstoreenabled' => false,\n"
        "    'updatechecker' => false,\n"
        "    'lookup_server' => '',\n"
        "    'proxy' => '127.0.0.1:9',\n"
        "    'trusted_domains' => array('127.0.0.1'),\n"
        "    'skeletondirectory' => '',\n"
        "    'templatedirectory' => '',\n"
        "    'mail_smtpmode' => 'null',\n"
        "    'mail_smtphost' => '',\n"
        ");\n"
    )


def nextcloud_server_command(name, ports_path, site_path):
    return [
        "docker", "run", "--pull", "never", "--rm", "--detach",
        "--network", "host", "--name", name,
        "--env", "PGSSLMODE=disable",
        "--env", "PGGSSENCMODE=disable",
        "--volume", f"{ports_path}:/etc/apache2/ports.conf:ro",
        "--volume", f"{site_path}:/etc/apache2/sites-available/000-default.conf:ro",
        NEXTCLOUD_IMAGE,
    ]


def nextcloud_install_command(name, proxy_port):
    script = (
        "php occ maintenance:install "
        f"--database pgsql --database-name {record.DATABASE} "
        f"--database-host 127.0.0.1:{proxy_port} "
        f"--database-user {NEXTCLOUD_DB_USER} "
        '--database-pass "$RECORD_DB_PASSWORD" '
        f"--admin-user {ADMIN_USER} "
        '--admin-pass "$RECORD_ADMIN_PASSWORD" '
        f"--admin-email {ADMIN_EMAIL}"
    )
    return [
        "docker", "exec", "--user", "www-data",
        "--env", "RECORD_DB_PASSWORD",
        "--env", "RECORD_ADMIN_PASSWORD",
        name, "sh", "-c", script,
    ]


def nextcloud_install_env(database_password, admin_password):
    return {
        "RECORD_DB_PASSWORD": database_password,
        "RECORD_ADMIN_PASSWORD": admin_password,
    }


def nextcloud_password_policy_command(name):
    return [
        "docker", "exec", "--user", "www-data", name,
        "php", "occ", "config:app:set", "password_policy",
        "enforceHaveIBeenPwned", "--value=0",
    ]


def nextcloud_database_command(postgres_port):
    script = (
        "psql --no-psqlrc --set ON_ERROR_STOP=1 "
        f"--host 127.0.0.1 --port {postgres_port} "
        f"--username postgres --dbname {record.DATABASE} <<'SQL'\n"
        "\\getenv nextcloud_password RECORD_DB_PASSWORD\n"
        f"CREATE ROLE {NEXTCLOUD_DB_USER} LOGIN NOCREATEDB NOCREATEROLE"
        " PASSWORD :'nextcloud_password';\n"
        f"ALTER DATABASE {record.DATABASE} OWNER TO {NEXTCLOUD_DB_USER};\n"
        "SQL\n"
    )
    return [
        "docker", "run", "--rm", "--pull", "never", "--network", "host",
        "--entrypoint", "sh",
        "--env", "PGPASSWORD",
        "--env", "RECORD_DB_PASSWORD",
        record.POSTGRES_IMAGE, "-c", script,
    ]


def nextcloud_database_env(postgres_password, database_password):
    return {
        "PGPASSWORD": postgres_password,
        "RECORD_DB_PASSWORD": database_password,
    }


def create_nextcloud_database_user(postgres_port, postgres_password,
                                   database_password):
    record._command(
        nextcloud_database_command(postgres_port),
        timeout=record.START_TIMEOUT,
        env=nextcloud_database_env(postgres_password, database_password),
    )


def configure_nextcloud(name, proxy_port, database_password, admin_password):
    record._command(
        nextcloud_install_command(name, proxy_port),
        timeout=record.START_TIMEOUT,
        env=nextcloud_install_env(database_password, admin_password),
    )
    record._command(
        nextcloud_password_policy_command(name),
        timeout=record.START_TIMEOUT,
    )


def nextcloud_cron_command(name):
    return [
        "docker", "exec", "--user", "www-data", name,
        "php", "cron.php",
    ]


def nextcloud_scan_command(name):
    return [
        "docker", "exec", "--user", "www-data", name,
        "php", "occ", "files:scan", "--all",
    ]


def nextcloud_config_command(name, config_path):
    return [
        "docker", "cp", str(config_path),
        f"{name}:/var/www/html/config/record.config.php",
    ]


def write_nextcloud_config(work_dir):
    path = Path(work_dir).resolve() / "record.config.php"
    path.write_text(nextcloud_config_php())
    path.chmod(0o644)
    return path


def _nextcloud_status(base_url):
    status, _, body = record._raw_request("GET", base_url + "/status.php")
    if status != 200:
        return None
    try:
        data = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def _wait_nextcloud(base_url, name, installed):
    deadline = time.monotonic() + NEXTCLOUD_TIMEOUT
    while time.monotonic() < deadline:
        if not record._container_running(name):
            raise RuntimeError("Nextcloud stopped before becoming ready")
        try:
            data = _nextcloud_status(base_url)
        except RuntimeError:
            data = None
        if data is not None and data.get("installed") is installed:
            if not installed or data.get("maintenance") is False:
                return
        time.sleep(0.5)
    raise RuntimeError("Nextcloud did not become ready")


@contextmanager
def nextcloud_server(proxy_port, work_dir):
    name = f"tenax-apps-nextcloud-{uuid.uuid4().hex[:12]}"
    port = record._free_port()
    base_url = f"http://127.0.0.1:{port}"
    work_dir = Path(work_dir).resolve()
    ports_path = work_dir / "ports.conf"
    site_path = work_dir / "000-default.conf"
    ports_path.write_text(nextcloud_apache_ports(port))
    site_path.write_text(nextcloud_apache_site(port))
    ports_path.chmod(0o644)
    site_path.chmod(0o644)
    started = False
    try:
        record._command(
            nextcloud_server_command(name, str(ports_path), str(site_path)),
            timeout=record.START_TIMEOUT,
        )
        started = True
        _wait_nextcloud(base_url, name, False)
        record._require_loopback("Nextcloud", port)

        def restart():
            record._command(
                ["docker", "restart", "--time", "10", name],
                timeout=record.START_TIMEOUT,
            )
            _wait_nextcloud(base_url, name, True)
            record._require_loopback("Nextcloud", port)

        yield base_url, name, restart
    finally:
        if started:
            record._stop_container(name)


def _json_body(raw):
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise RuntimeError("Nextcloud response is not JSON") from None


def _with_format(path):
    separator = "&" if "?" in path else "?"
    return path + separator + "format=json"


def _ocs_call(base_url, request, username, password, method, path,
              fields=None):
    headers = {"Accept": "application/json", "OCS-APIRequest": "true"}
    body = None
    if fields is not None:
        body = urllib.parse.urlencode(fields).encode("utf-8")
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    status, _, raw = request(
        method,
        base_url.rstrip("/") + _with_format(path),
        body=body,
        headers=headers,
        username=username,
        password=password,
    )
    if not 200 <= status < 300:
        raise RuntimeError(
            f"Nextcloud OCS request failed: {method} {path} -> HTTP {status}"
        )
    response = _json_body(raw)
    ocs = response.get("ocs") if isinstance(response, dict) else None
    meta = ocs.get("meta") if isinstance(ocs, dict) else None
    if not isinstance(meta, dict) or meta.get("status") != "ok":
        raise RuntimeError(f"Nextcloud OCS request failed: {method} {path}")
    return ocs.get("data")


def _quote_path(path):
    return urllib.parse.quote(path.strip("/"), safe="/")


def _dav_url(base_url, path):
    return base_url.rstrip("/") + path


def _dav_call(base_url, request, username, password, method, path, *,
              body=None, headers=None, allowed=(200,)):
    status, response_headers, raw = request(
        method,
        _dav_url(base_url, path),
        body=body,
        headers=headers or {},
        username=username,
        password=password,
    )
    if status not in allowed:
        raise RuntimeError(
            f"Nextcloud WebDAV request failed: {method} {path} -> HTTP {status}"
        )
    return response_headers, raw


def _dav_get(base_url, request, username, password, path):
    status, _, raw = request(
        "GET",
        _dav_url(base_url, path),
        headers={},
        username=username,
        password=password,
    )
    return status, raw


def _dav_xml(raw):
    try:
        return ET.fromstring(raw)
    except ET.ParseError:
        raise RuntimeError("Nextcloud WebDAV response is not XML") from None


def _tag(namespace, name):
    return f"{{{namespace}}}{name}"


def _dav_responses(root):
    return [
        child for child in root
        if child.tag == _tag(DAV, "response")
    ]


def _dav_href(response):
    for child in response:
        if child.tag == _tag(DAV, "href") and child.text:
            href = child.text.strip()
            return urllib.parse.unquote(urllib.parse.urlsplit(href).path)
    raise RuntimeError("Nextcloud WebDAV response has no href")


def _dav_prop_element(response, namespace, name):
    for propstat in response:
        if propstat.tag != _tag(DAV, "propstat"):
            continue
        status = ""
        for child in propstat:
            if child.tag == _tag(DAV, "status") and child.text:
                status = child.text
        if status and "200" not in status:
            continue
        for prop in propstat:
            if prop.tag != _tag(DAV, "prop"):
                continue
            for item in prop:
                if item.tag == _tag(namespace, name):
                    return item
    return None


def _dav_prop_text(response, namespace, name):
    item = _dav_prop_element(response, namespace, name)
    if item is None:
        return None
    return (item.text or "").strip()


def _dav_find_response(root, path):
    target = path.strip("/")
    for response in _dav_responses(root):
        if _dav_href(response).strip("/") == target:
            return response
    return None


def _file_dav_path(user, relative):
    return f"/remote.php/dav/files/{urllib.parse.quote(user)}/{_quote_path(relative)}"


def _propfind_body(properties):
    return (
        '<?xml version="1.0"?>'
        '<d:propfind xmlns:d="DAV:" '
        'xmlns:oc="http://owncloud.org/ns" '
        'xmlns:nc="http://nextcloud.org/ns">'
        f"<d:prop>{properties}</d:prop>"
        "</d:propfind>"
    ).encode("utf-8")


def _create_nextcloud_users(base_url, request, admin_password, password):
    _ocs_call(
        base_url, request, ADMIN_USER, admin_password,
        "POST", "/ocs/v2.php/cloud/groups", {"groupid": GROUP},
    )
    for login, display_name in (
        (USER_ONE, USER_ONE_NAME),
        (USER_TWO, USER_TWO_NAME),
    ):
        _ocs_call(
            base_url, request, ADMIN_USER, admin_password,
            "POST", "/ocs/v2.php/cloud/users",
            {
                "userid": login,
                "password": password,
                "displayName": display_name,
                "email": f"{login}@example.invalid",
            },
        )
        _ocs_call(
            base_url, request, ADMIN_USER, admin_password,
            "POST",
            f"/ocs/v2.php/cloud/users/{urllib.parse.quote(login)}/groups",
            {"groupid": GROUP},
        )


def _create_nextcloud_folders(base_url, request, password):
    _dav_call(
        base_url, request, USER_ONE, password, "MKCOL",
        _file_dav_path(USER_ONE, FOLDER), allowed=(201,),
    )
    _dav_call(
        base_url, request, USER_ONE, password, "MKCOL",
        _file_dav_path(USER_ONE, f"{FOLDER}/{ARCHIVE}"), allowed=(201,),
    )


def _create_and_version_file(base_url, request, password):
    main_path = f"{FOLDER}/{MAIN_FILE}"
    _dav_call(
        base_url, request, USER_ONE, password, "PUT",
        _file_dav_path(USER_ONE, main_path),
        body=FILE_FIRST,
        headers={
            "Content-Type": "application/octet-stream",
            "X-OC-Mtime": OLDER_MTIME,
        },
        allowed=(201,),
    )
    _dav_call(
        base_url, request, USER_ONE, password, "PUT",
        _file_dav_path(USER_ONE, main_path),
        body=FILE_SECOND,
        headers={
            "Content-Type": "application/octet-stream",
            "X-OC-Mtime": NEWER_MTIME,
        },
        allowed=(200, 201, 204),
    )
    status, raw = _dav_get(
        base_url, request, USER_ONE, password,
        _file_dav_path(USER_ONE, main_path),
    )
    _need(
        status == 200 and raw == FILE_SECOND,
        "Nextcloud file read failed",
    )
    _, raw = _dav_call(
        base_url, request, USER_ONE, password, "PROPFIND",
        _file_dav_path(USER_ONE, FOLDER),
        body=_propfind_body("<d:displayname/><oc:fileid/><d:resourcetype/>"),
        headers={"Depth": "1", "Content-Type": "text/xml"},
        allowed=(207,),
    )
    root = _dav_xml(raw)
    response = _dav_find_response(root, _file_dav_path(USER_ONE, main_path))
    _need(response is not None, "Nextcloud folder list returned no file")
    file_id = _dav_prop_text(response, OC, "fileid")
    _need(file_id, "Nextcloud folder list returned no file id")
    return file_id


def _move_and_copy_files(base_url, request, password):
    _dav_call(
        base_url, request, USER_ONE, password, "PUT",
        _file_dav_path(USER_ONE, f"{FOLDER}/{MOVE_SOURCE}"),
        body=MOVE_CONTENT,
        headers={"Content-Type": "application/octet-stream"},
        allowed=(201,),
    )
    _dav_call(
        base_url, request, USER_ONE, password, "MOVE",
        _file_dav_path(USER_ONE, f"{FOLDER}/{MOVE_SOURCE}"),
        headers={
            "Destination": _dav_url(
                base_url,
                _file_dav_path(USER_ONE, f"{FOLDER}/{ARCHIVE}/{MOVED_FILE}"),
            ),
            "Overwrite": "T",
        },
        allowed=(200, 201, 204),
    )
    _dav_call(
        base_url, request, USER_ONE, password, "COPY",
        _file_dav_path(USER_ONE, f"{FOLDER}/{ARCHIVE}/{MOVED_FILE}"),
        headers={
            "Destination": _dav_url(
                base_url,
                _file_dav_path(USER_ONE, f"{FOLDER}/{COPY_FILE}"),
            ),
            "Overwrite": "T",
        },
        allowed=(200, 201, 204),
    )


def _delete_and_restore_file(base_url, request, password):
    deleted_path = f"{FOLDER}/{TRASH_FILE}"
    _dav_call(
        base_url, request, USER_ONE, password, "PUT",
        _file_dav_path(USER_ONE, deleted_path),
        body=TRASH_CONTENT,
        headers={"Content-Type": "application/octet-stream"},
        allowed=(201,),
    )
    _dav_call(
        base_url, request, USER_ONE, password, "DELETE",
        _file_dav_path(USER_ONE, deleted_path),
        allowed=(200, 204),
    )
    _, raw = _dav_call(
        base_url, request, USER_ONE, password, "PROPFIND",
        f"/remote.php/dav/trashbin/{urllib.parse.quote(USER_ONE)}/trash",
        body=_propfind_body(
            "<nc:trashbin-filename/>"
            "<nc:trashbin-original-location/>"
            "<nc:trashbin-deletion-time/>"
        ),
        headers={"Depth": "1", "Content-Type": "text/xml"},
        allowed=(207,),
    )
    root = _dav_xml(raw)
    item_path = None
    for response in _dav_responses(root):
        location = _dav_prop_text(response, NC, "trashbin-original-location")
        if location is None:
            continue
        if location.strip("/") == deleted_path:
            item_path = _dav_href(response)
            break
    _need(item_path is not None, "Nextcloud trashbin did not list the file")
    trash_item = urllib.parse.unquote(item_path.rstrip("/").rsplit("/", 1)[-1])
    _dav_call(
        base_url, request, USER_ONE, password, "MOVE",
        urllib.parse.quote(item_path, safe="/"),
        headers={
            "Destination": _dav_url(
                base_url,
                f"/remote.php/dav/trashbin/{urllib.parse.quote(USER_ONE)}/"
                f"restore/{urllib.parse.quote(trash_item)}",
            ),
            "Overwrite": "T",
        },
        allowed=(200, 201, 204),
    )
    status, raw = _dav_get(
        base_url, request, USER_ONE, password,
        _file_dav_path(USER_ONE, deleted_path),
    )
    _need(
        status == 200 and raw == TRASH_CONTENT,
        "Nextcloud restored file read failed",
    )
    return trash_item


def _restore_old_version(base_url, request, password, file_id):
    versions_path = (
        f"/remote.php/dav/versions/{urllib.parse.quote(USER_ONE)}/"
        f"versions/{urllib.parse.quote(file_id)}"
    )
    _, raw = _dav_call(
        base_url, request, USER_ONE, password, "PROPFIND",
        versions_path,
        body=_propfind_body("<d:displayname/>"),
        headers={"Depth": "1", "Content-Type": "text/xml"},
        allowed=(207,),
    )
    root = _dav_xml(raw)
    version_path = None
    version_name = None
    for response in _dav_responses(root):
        href = _dav_href(response).rstrip("/")
        if href == versions_path:
            continue
        candidate = urllib.parse.unquote(href.rsplit("/", 1)[-1])
        if candidate:
            version_path = href
            version_name = candidate
            break
    _need(version_name is not None, "Nextcloud file has no older version")
    _dav_call(
        base_url, request, USER_ONE, password, "MOVE",
        urllib.parse.quote(version_path, safe="/"),
        headers={
            "Destination": _dav_url(
                base_url,
                f"/remote.php/dav/versions/{urllib.parse.quote(USER_ONE)}/"
                f"restore/{urllib.parse.quote(version_name)}",
            ),
            "Overwrite": "T",
        },
        allowed=(200, 201, 204),
    )
    status, raw = _dav_get(
        base_url, request, USER_ONE, password,
        _file_dav_path(USER_ONE, f"{FOLDER}/{MAIN_FILE}"),
    )
    _need(
        status == 200 and raw == FILE_FIRST,
        "Nextcloud restored version read failed",
    )
    return version_name


def _set_favourite(base_url, request, password):
    body = (
        '<?xml version="1.0"?>'
        '<d:propertyupdate xmlns:d="DAV:" '
        'xmlns:oc="http://owncloud.org/ns">'
        "<d:set><d:prop><oc:favorite>1</oc:favorite></d:prop></d:set>"
        "</d:propertyupdate>"
    ).encode("utf-8")
    _dav_call(
        base_url, request, USER_ONE, password, "PROPPATCH",
        _file_dav_path(USER_ONE, f"{FOLDER}/{MAIN_FILE}"),
        body=body,
        headers={"Content-Type": "text/xml"},
        allowed=(200, 207),
    )


def _create_and_assign_tag(base_url, request, admin_password, password,
                           file_id):
    body = json.dumps({
        "name": TAG_NAME,
        "userVisible": True,
        "userAssignable": True,
    }).encode("utf-8")
    _dav_call(
        base_url, request, ADMIN_USER, admin_password, "POST",
        "/remote.php/dav/systemtags",
        body=body,
        headers={"Content-Type": "application/json"},
        allowed=(200, 201),
    )
    _, raw = _dav_call(
        base_url, request, ADMIN_USER, admin_password, "PROPFIND",
        "/remote.php/dav/systemtags",
        body=_propfind_body(
            "<oc:id/><oc:display-name/>"
            "<oc:user-visible/><oc:user-assignable/>"
        ),
        headers={"Depth": "1", "Content-Type": "text/xml"},
        allowed=(207,),
    )
    root = _dav_xml(raw)
    tag_id = None
    for response in _dav_responses(root):
        display_name = _dav_prop_text(response, OC, "display-name")
        if display_name != TAG_NAME:
            continue
        tag_id = _dav_prop_text(response, OC, "id")
        if not tag_id:
            tag_id = _dav_href(response).rstrip("/").rsplit("/", 1)[-1]
        break
    _need(tag_id, "Nextcloud system tags did not list the tag")
    _dav_call(
        base_url, request, USER_ONE, password, "PUT",
        f"/remote.php/dav/systemtags-relations/files/"
        f"{urllib.parse.quote(file_id)}/{urllib.parse.quote(tag_id)}",
        allowed=(200, 201, 204),
    )
    return tag_id


def _share_folder_and_read(base_url, request, password):
    data = _ocs_call(
        base_url, request, USER_ONE, password, "POST",
        "/ocs/v2.php/apps/files_sharing/api/v1/shares",
        {
            "path": f"/{FOLDER}",
            "shareType": "0",
            "shareWith": USER_TWO,
            "permissions": "31",
        },
    )
    _need(isinstance(data, dict), "Nextcloud share returned no data")
    share_id = data.get("id")
    _need(share_id, "Nextcloud share returned no id")
    share_target = data.get("file_target")
    _need(
        isinstance(share_target, str) and share_target,
        "Nextcloud share returned no target",
    )
    target = share_target.lstrip("/")
    status, raw = _dav_get(
        base_url, request, USER_TWO, password,
        _file_dav_path(USER_TWO, f"{target}/{MAIN_FILE}"),
    )
    _need(
        status == 200 and raw == FILE_FIRST,
        "Nextcloud shared file read failed",
    )
    return str(share_id), share_target


def _create_calendar_event(base_url, request, password):
    calendar_path = (
        f"/remote.php/dav/calendars/{urllib.parse.quote(USER_ONE)}/"
        f"{urllib.parse.quote(CALENDAR)}/"
    )
    body = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<c:mkcalendar xmlns:d="DAV:" '
        'xmlns:c="urn:ietf:params:xml:ns:caldav">'
        "<d:set><d:prop>"
        f"<d:displayname>{CALENDAR_NAME}</d:displayname>"
        "<c:supported-calendar-component-set>"
        '<c:comp name="VEVENT"/>'
        "</c:supported-calendar-component-set>"
        "</d:prop></d:set></c:mkcalendar>"
    ).encode("utf-8")
    _dav_call(
        base_url, request, USER_ONE, password, "MKCALENDAR",
        calendar_path,
        body=body,
        headers={"Content-Type": "text/xml"},
        allowed=(200, 201),
    )
    event = (
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "PRODID:-//Tenax//Record//EN\r\n"
        "BEGIN:VEVENT\r\n"
        "UID:record-event@example.invalid\r\n"
        "DTSTAMP:20260102T000000Z\r\n"
        "DTSTART:20260102T100000Z\r\n"
        "DTEND:20260102T110000Z\r\n"
        f"SUMMARY:{EVENT_SUMMARY}\r\n"
        "END:VEVENT\r\n"
        "END:VCALENDAR\r\n"
    ).encode("utf-8")
    _dav_call(
        base_url, request, USER_ONE, password, "PUT",
        calendar_path + urllib.parse.quote(EVENT_FILE),
        body=event,
        headers={"Content-Type": "text/calendar; charset=utf-8"},
        allowed=(200, 201, 204),
    )


def _create_addressbook_contact(base_url, request, password):
    addressbook_path = (
        f"/remote.php/dav/addressbooks/users/{urllib.parse.quote(USER_ONE)}/"
        f"{urllib.parse.quote(ADDRESSBOOK)}/"
    )
    body = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<d:mkcol xmlns:d="DAV:" '
        'xmlns:card="urn:ietf:params:xml:ns:carddav">'
        "<d:set><d:prop>"
        "<d:resourcetype><d:collection/><card:addressbook/></d:resourcetype>"
        f"<d:displayname>{ADDRESSBOOK_NAME}</d:displayname>"
        "</d:prop></d:set></d:mkcol>"
    ).encode("utf-8")
    _dav_call(
        base_url, request, USER_ONE, password, "MKCOL",
        addressbook_path,
        body=body,
        headers={"Content-Type": "text/xml"},
        allowed=(200, 201),
    )
    contact = (
        "BEGIN:VCARD\r\n"
        "VERSION:3.0\r\n"
        "UID:record-contact@example.invalid\r\n"
        f"FN:{CONTACT_NAME}\r\n"
        f"EMAIL;TYPE=INTERNET:{CONTACT_EMAIL}\r\n"
        "END:VCARD\r\n"
    ).encode("utf-8")
    _dav_call(
        base_url, request, USER_ONE, password, "PUT",
        addressbook_path + urllib.parse.quote(CONTACT_FILE),
        body=contact,
        headers={"Content-Type": "text/vcard; charset=utf-8"},
        allowed=(200, 201, 204),
    )


def _search_file(base_url, request, password):
    body = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<d:searchrequest xmlns:d="DAV:" '
        'xmlns:oc="http://owncloud.org/ns">'
        "<d:basicsearch><d:select><d:prop><d:displayname/></d:prop></d:select>"
        "<d:from><d:scope>"
        f"<d:href>/files/{USER_ONE}</d:href>"
        "<d:depth>infinity</d:depth>"
        "</d:scope></d:from>"
        "<d:where><d:like><d:prop><d:displayname/></d:prop>"
        f"<d:literal>%{SEARCH_TERM}%</d:literal>"
        "</d:like></d:where><d:orderby/>"
        "</d:basicsearch></d:searchrequest>"
    ).encode("utf-8")
    _, raw = _dav_call(
        base_url, request, USER_ONE, password, "SEARCH",
        "/remote.php/dav/",
        body=body,
        headers={"Content-Type": "text/xml"},
        allowed=(200, 207),
    )
    root = _dav_xml(raw)
    for response in _dav_responses(root):
        href = _dav_href(response)
        display = _dav_prop_text(response, DAV, "displayname")
        if href.rstrip("/").endswith("/" + MAIN_FILE) or display == MAIN_FILE:
            return
    raise RuntimeError("Nextcloud search returned no file")


def exercise_nextcloud(base_url, request, *, admin_password, password):
    created = {}
    _create_nextcloud_users(base_url, request, admin_password, password)
    _create_nextcloud_folders(base_url, request, password)
    file_id = _create_and_version_file(base_url, request, password)
    _move_and_copy_files(base_url, request, password)
    trash_item = _delete_and_restore_file(base_url, request, password)
    version = _restore_old_version(base_url, request, password, file_id)
    _set_favourite(base_url, request, password)
    tag_id = _create_and_assign_tag(
        base_url, request, admin_password, password, file_id,
    )
    share_id, share_target = _share_folder_and_read(
        base_url, request, password,
    )
    _create_calendar_event(base_url, request, password)
    _create_addressbook_contact(base_url, request, password)
    _search_file(base_url, request, password)
    created.update({
        "users": [USER_ONE, USER_TWO],
        "group": GROUP,
        "file_id": file_id,
        "version": version,
        "trash_item": trash_item,
        "tag_id": tag_id,
        "share_id": share_id,
        "share_target": share_target,
    })
    return created


def _verify_nextcloud(base_url, request, *, admin_password, password, created):
    for user in (USER_ONE, USER_TWO):
        try:
            data = _ocs_call(
                base_url, request, ADMIN_USER, admin_password, "GET",
                f"/ocs/v2.php/cloud/users/{urllib.parse.quote(user)}",
            )
        except RuntimeError:
            raise RuntimeError("Nextcloud user did not survive restart") from None
        _need(
            isinstance(data, dict)
            and data.get("id") == user
            and (data.get("displayname") or data.get("display-name")),
            "Nextcloud user did not survive restart",
        )
    try:
        group = _ocs_call(
            base_url, request, ADMIN_USER, admin_password, "GET",
            f"/ocs/v2.php/cloud/groups/{urllib.parse.quote(GROUP)}",
        )
    except RuntimeError:
        raise RuntimeError("Nextcloud group did not survive restart") from None
    members = group.get("users") if isinstance(group, dict) else None
    _need(
        isinstance(members, list)
        and set(created["users"]) <= set(members),
        "Nextcloud group did not survive restart",
    )
    main_path = _file_dav_path(USER_ONE, f"{FOLDER}/{MAIN_FILE}")
    status, raw = _dav_get(base_url, request, USER_ONE, password, main_path)
    _need(status == 200, "Nextcloud file did not survive restart")
    _need(
        raw == FILE_FIRST,
        "Nextcloud restored version did not survive restart",
    )
    status, raw = _dav_get(
        base_url, request, USER_ONE, password,
        _file_dav_path(USER_ONE, f"{FOLDER}/{ARCHIVE}/{MOVED_FILE}"),
    )
    _need(
        status == 200 and raw == MOVE_CONTENT,
        "Nextcloud moved file did not survive restart",
    )
    status, raw = _dav_get(
        base_url, request, USER_ONE, password,
        _file_dav_path(USER_ONE, f"{FOLDER}/{COPY_FILE}"),
    )
    _need(
        status == 200 and raw == MOVE_CONTENT,
        "Nextcloud copied file did not survive restart",
    )
    status, raw = _dav_get(
        base_url, request, USER_ONE, password,
        _file_dav_path(USER_ONE, f"{FOLDER}/{TRASH_FILE}"),
    )
    _need(
        status == 200 and raw == TRASH_CONTENT,
        "Nextcloud restored file did not survive restart",
    )
    _, raw = _dav_call(
        base_url, request, USER_ONE, password, "PROPFIND", main_path,
        body=_propfind_body(
            "<oc:favorite/><oc:tags/><nc:system-tags/>"
        ),
        headers={"Depth": "0", "Content-Type": "text/xml"},
        allowed=(207,),
    )
    main_response = _dav_find_response(_dav_xml(raw), main_path)
    _need(
        main_response is not None
        and _dav_prop_text(main_response, OC, "favorite") == "1",
        "Nextcloud favourite did not survive restart",
    )
    tag_names = set()
    if main_response is not None:
        tags = _dav_prop_element(main_response, NC, "system-tags")
        if tags is not None:
            for tag in tags:
                if tag.tag == _tag(NC, "system-tag"):
                    tag_names.add((tag.text or "").strip())
        tags = _dav_prop_element(main_response, OC, "tags")
        if tags is not None:
            for tag in tags:
                if tag.tag == _tag(OC, "tag"):
                    tag_names.add((tag.text or "").strip())
    _need(
        TAG_NAME in tag_names,
        "Nextcloud tag did not survive restart",
    )
    try:
        shares = _ocs_call(
            base_url, request, USER_TWO, password, "GET",
            "/ocs/v2.php/apps/files_sharing/api/v1/shares?shared_with_me=true",
        )
    except RuntimeError:
        raise RuntimeError("Nextcloud share did not survive restart") from None
    _need(
        isinstance(shares, list)
        and any(
            isinstance(share, dict)
            and str(share.get("id")) == str(created["share_id"])
            for share in shares
        ),
        "Nextcloud share did not survive restart",
    )
    share_target = created["share_target"].lstrip("/")
    status, raw = _dav_get(
        base_url, request, USER_TWO, password,
        _file_dav_path(USER_TWO, f"{share_target}/{MAIN_FILE}"),
    )
    _need(
        status == 200 and raw == FILE_FIRST,
        "Nextcloud share did not survive restart",
    )
    status, raw = _dav_get(
        base_url, request, USER_ONE, password,
        f"/remote.php/dav/calendars/{urllib.parse.quote(USER_ONE)}/"
        f"{urllib.parse.quote(CALENDAR)}/{urllib.parse.quote(EVENT_FILE)}",
    )
    _need(
        status == 200 and f"SUMMARY:{EVENT_SUMMARY}".encode("utf-8") in raw,
        "Nextcloud event did not survive restart",
    )
    status, raw = _dav_get(
        base_url, request, USER_ONE, password,
        f"/remote.php/dav/addressbooks/users/"
        f"{urllib.parse.quote(USER_ONE)}/"
        f"{urllib.parse.quote(ADDRESSBOOK)}/{urllib.parse.quote(CONTACT_FILE)}",
    )
    _need(
        status == 200 and f"FN:{CONTACT_NAME}".encode("utf-8") in raw,
        "Nextcloud contact did not survive restart",
    )


def record_nextcloud(out_path, *, request=None, exercise=None):
    request = request or record._raw_request
    exercise = exercise or exercise_nextcloud
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(
        prefix="tenax-apps-", dir=out_path.parent
    ) as temp:
        work_dir = Path(temp)
        postgres_password = secrets.token_hex(16)
        database_password = secrets.token_hex(16)
        admin_password = "Rec-" + secrets.token_hex(16) + "A1!"
        user_password = "Rec-" + secrets.token_hex(16) + "A1!"
        stop_path = work_dir / "capture.stop"
        wire_path = work_dir / "capture.wire"
        with postgres_server(postgres_password) as postgres_port:
            create_nextcloud_database_user(
                postgres_port, postgres_password, database_password,
            )
            with capture_proxy(
                postgres_port, stop_path, wire_path
            ) as proxy_port:
                with nextcloud_server(
                    proxy_port, work_dir
                ) as (base_url, name, restart):
                    config_path = write_nextcloud_config(work_dir)
                    record._command(
                        nextcloud_config_command(name, config_path),
                        timeout=record.START_TIMEOUT,
                    )
                    configure_nextcloud(
                        name, proxy_port, database_password, admin_password
                    )
                    _wait_nextcloud(base_url, name, True)
                    created = exercise(
                        base_url,
                        request,
                        admin_password=admin_password,
                        password=user_password,
                    )
                    record._command(
                        nextcloud_cron_command(name),
                        timeout=record.START_TIMEOUT,
                    )
                    record._command(
                        nextcloud_scan_command(name),
                        timeout=record.START_TIMEOUT,
                    )
                    restart()
                    _verify_nextcloud(
                        base_url,
                        request,
                        admin_password=admin_password,
                        password=user_password,
                        created=created,
                    )
        record._save_recording(out_path, wire_path, work_dir)
