import json
import sys
import tempfile
import unittest
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nextcloud
import record

IMAGE = (
    "nextcloud@sha256:"
    "83198f8963964ecc32e373af91b18f3b19600c51afd9d3ec908d52099c22def8"
)
ADMIN_PASSWORD = "fake-admin-password"
USER_PASSWORD = "fake-user-password"
BASE = "http://127.0.0.1:18080"
DAV = "DAV:"
OC = "http://owncloud.org/ns"
NC = "http://nextcloud.org/ns"


def _token(args, flag):
    index = args.index(flag) + 1
    return args[index]


def _multistatus(responses):
    parts = [
        '<?xml version="1.0"?>',
        '<d:multistatus xmlns:d="DAV:" xmlns:oc="http://owncloud.org/ns" '
        'xmlns:nc="http://nextcloud.org/ns">',
    ]
    for href, props in responses:
        parts.append(
            "<d:response>"
            f"<d:href>{escape(href)}</d:href>"
            "<d:propstat>"
            f"<d:prop>{props}</d:prop>"
            "<d:status>HTTP/1.1 200 OK</d:status>"
            "</d:propstat>"
            "</d:response>"
        )
    parts.append("</d:multistatus>")
    return "".join(parts).encode("utf-8")


def _ocs_response(data):
    body = {
        "ocs": {
            "meta": {"status": "ok", "statuscode": 200, "message": "OK"},
            "data": data,
        }
    }
    return 200, [("Content-Type", "application/json")], json.dumps(body).encode("utf-8")


class FakeNextcloud:
    def __init__(self):
        self.next_id = 5000
        self.calls = []
        self.users = {}
        self.groups = {}
        self.folders = {}
        self.files = {}
        self.file_mtimes = {}
        self.file_ids = {}
        self.versions = {}
        self.trash = {}
        self.favorites = set()
        self.tags = {}
        self.tag_relations = set()
        self.shares = {}
        self.calendars = set()
        self.events = {}
        self.addressbooks = set()
        self.contacts = {}
        self.deleted_trash_name = ""

    def _id(self):
        self.next_id += 7
        return self.next_id

    def _auth(self, username, password):
        if username == nextcloud.ADMIN_USER:
            return password == ADMIN_PASSWORD
        return username in self.users and password == USER_PASSWORD

    def _header(self, headers, name):
        for key, value in headers.items():
            if key.lower() == name.lower():
                return value
        return ""

    def _path(self, url):
        parts = urllib.parse.urlsplit(url)
        return urllib.parse.unquote(parts.path), urllib.parse.parse_qs(parts.query)

    def _dav_href(self, user, path):
        return "/remote.php/dav/files/{}/{}".format(
            urllib.parse.quote(user), urllib.parse.quote(path.strip("/"), safe="/"),
        )

    def _own_file(self, user, path):
        key = (user, path.strip("/"))
        if key in self.files:
            return key
        for share in self.shares.values():
            if share["share_with"] != user:
                continue
            target = share["file_target"].strip("/")
            if path.strip("/") == target:
                return share["owner"], share["path"]
            prefix = target + "/"
            if path.strip("/").startswith(prefix):
                remainder = path.strip("/")[len(prefix):]
                mapped = share["path"] + "/" + remainder
                if (share["owner"], mapped) in self.files:
                    return share["owner"], mapped
        return None

    def _file_props(self, user, path, folder=False):
        key = (user, path)
        file_id = self.folders.get(key) if folder else self.file_ids.get(key)
        favorite = 1 if (user, path) in self.favorites else 0
        tags = []
        if file_id is not None:
            for relation_file, tag_id in self.tag_relations:
                if relation_file == int(file_id) and tag_id in self.tags:
                    tags.append(self.tags[tag_id]["name"])
        tag_xml = "".join(f"<oc:tag>{escape(name)}</oc:tag>" for name in sorted(tags))
        system_tag_xml = "".join(
            f"<nc:system-tag>{escape(name)}</nc:system-tag>" for name in sorted(tags)
        )
        name = path.rsplit("/", 1)[-1]
        resource = "<d:collection/>" if folder else ""
        return (
            f"<d:displayname>{escape(name)}</d:displayname>"
            f"<d:resourcetype>{resource}</d:resourcetype>"
            f"<oc:fileid>{file_id}</oc:fileid>"
            f"<oc:favorite>{favorite}</oc:favorite>"
            f"<oc:tags>{tag_xml}</oc:tags>"
            f"<nc:system-tags>{system_tag_xml}</nc:system-tags>"
        )

    def _propfind_files(self, user, path, depth):
        path = path.strip("/")
        key = (user, path)
        if key in self.files:
            responses = [(self._dav_href(user, path), self._file_props(user, path))]
            return 207, [], _multistatus(responses)
        if key not in self.folders:
            found = self._own_file(user, path)
            if found is not None:
                owner, mapped = found
                responses = [
                    (self._dav_href(user, path), self._file_props(owner, mapped))
                ]
                return 207, [], _multistatus(responses)
            return 404, [], b""
        responses = [(self._dav_href(user, path), self._file_props(user, path, True))]
        if depth != "0":
            prefix = path + "/"
            for (owner, child), _folder_id in self.folders.items():
                if owner != user or not child.startswith(prefix):
                    continue
                remainder = child[len(prefix):]
                if "/" not in remainder:
                    responses.append(
                        (self._dav_href(user, child), self._file_props(user, child, True))
                    )
            for (owner, child), _content in self.files.items():
                if owner != user or not child.startswith(prefix):
                    continue
                remainder = child[len(prefix):]
                if "/" not in remainder:
                    responses.append(
                        (self._dav_href(user, child), self._file_props(user, child))
                    )
        return 207, [], _multistatus(responses)

    def _propfind_trash(self, user):
        responses = []
        for (owner, name), item in sorted(self.trash.items()):
            if owner != user:
                continue
            href = f"/remote.php/dav/trashbin/{urllib.parse.quote(user)}/trash/{urllib.parse.quote(name)}"
            props = (
                f"<nc:trashbin-filename>{escape(item['path'].rsplit('/', 1)[-1])}</nc:trashbin-filename>"
                f"<nc:trashbin-original-location>/{escape(item['path'])}</nc:trashbin-original-location>"
                "<nc:trashbin-deletion-time>1</nc:trashbin-deletion-time>"
            )
            responses.append((href, props))
        return 207, [], _multistatus(responses)

    def _propfind_versions(self, user, file_id):
        responses = []
        for (owner, path), items in self.versions.items():
            if owner != user or str(self.file_ids.get((owner, path))) != str(file_id):
                continue
            for version, _content in items:
                href = (
                    f"/remote.php/dav/versions/{urllib.parse.quote(user)}/"
                    f"versions/{file_id}/{urllib.parse.quote(version)}"
                )
                responses.append(
                    (href, f"<d:displayname>{escape(version)}</d:displayname>")
                )
        return 207, [], _multistatus(responses)

    def _propfind_tags(self):
        responses = []
        for tag_id, tag in sorted(self.tags.items()):
            href = f"/remote.php/dav/systemtags/{tag_id}"
            props = (
                f"<oc:id>{tag_id}</oc:id>"
                f"<oc:display-name>{escape(tag['name'])}</oc:display-name>"
                f"<oc:user-visible>{str(tag['visible']).lower()}</oc:user-visible>"
                f"<oc:user-assignable>{str(tag['assignable']).lower()}</oc:user-assignable>"
            )
            responses.append((href, props))
        return 207, [], _multistatus(responses)

    def _propfind_search(self, user, body):
        root = ET.fromstring(body)
        text = ""
        scope = ""
        for element in root.iter():
            if element.tag == f"{{{DAV}}}literal":
                text = element.text or ""
            if element.tag == f"{{{DAV}}}href":
                scope = element.text or ""
        needle = text.strip("%")
        scope_path = scope.strip("/")
        prefix = f"files/{user}"
        if scope_path.startswith(prefix):
            folder = scope_path[len(prefix):].strip("/")
        else:
            folder = ""
        responses = []
        for (owner, path), _content in self.files.items():
            if owner != user or needle not in path:
                continue
            if folder and not (path == folder or path.startswith(folder + "/")):
                continue
            responses.append((self._dav_href(user, path), self._file_props(user, path)))
        return 207, [], _multistatus(responses)

    def _dav(self, method, user, path, query, body, headers):
        if path.startswith("/remote.php/dav/files/"):
            prefix_end = path.index("/", len("/remote.php/dav/files/"))
            owner = path[len("/remote.php/dav/files/"):prefix_end]
            relative = path[prefix_end + 1:]
            if owner != user:
                return 403, [], b""
            if method == "MKCOL":
                self.folders[(owner, relative.strip("/"))] = self._id()
                return 201, [], b""
            if method == "PROPFIND":
                return self._propfind_files(owner, relative, self._header(headers, "Depth"))
            if method == "PUT":
                key = (owner, relative.strip("/"))
                mtime = self._header(headers, "X-OC-Mtime")
                if key in self.files:
                    old_mtime = self.file_mtimes.get(key, "")
                    if mtime and mtime != old_mtime:
                        self.versions.setdefault(key, []).append(
                            (old_mtime or str(self._id()), self.files[key])
                        )
                    status = 204
                else:
                    self.file_ids[key] = self._id()
                    status = 201
                self.files[key] = bytes(body or b"")
                if mtime:
                    self.file_mtimes[key] = mtime
                return status, [], b""
            if method == "GET":
                key = self._own_file(owner, relative)
                if key is None:
                    return 404, [], b""
                return 200, [], self.files[key]
            if method == "PROPPATCH":
                root = ET.fromstring(body)
                value = None
                for element in root.iter():
                    if element.tag == f"{{{OC}}}favorite":
                        value = (element.text or "").strip()
                if value == "1":
                    self.favorites.add((owner, relative.strip("/")))
                elif value == "0":
                    self.favorites.discard((owner, relative.strip("/")))
                return 207, [], _multistatus([])
            if method == "MOVE":
                source = relative.strip("/")
                destination = urllib.parse.urlsplit(
                    self._header(headers, "Destination")
                ).path
                destination_prefix = f"/remote.php/dav/files/{owner}/"
                target = urllib.parse.unquote(destination[len(destination_prefix):]).strip("/")
                if (owner, source) in self.files:
                    self.files[(owner, target)] = self.files.pop((owner, source))
                    self.file_ids[(owner, target)] = self.file_ids.pop((owner, source))
                    if (owner, source) in self.file_mtimes:
                        self.file_mtimes[(owner, target)] = self.file_mtimes.pop((owner, source))
                    return 201, [], b""
                if (owner, source) in self.folders:
                    folder_id = self.folders.pop((owner, source))
                    self.folders[(owner, target)] = folder_id
                    return 201, [], b""
                return 404, [], b""
            if method == "COPY":
                source = relative.strip("/")
                destination = urllib.parse.urlsplit(
                    self._header(headers, "Destination")
                ).path
                destination_prefix = f"/remote.php/dav/files/{owner}/"
                target = urllib.parse.unquote(destination[len(destination_prefix):]).strip("/")
                if (owner, source) not in self.files:
                    return 404, [], b""
                self.files[(owner, target)] = self.files[(owner, source)]
                self.file_ids[(owner, target)] = self._id()
                if (owner, source) in self.file_mtimes:
                    self.file_mtimes[(owner, target)] = self.file_mtimes[(owner, source)]
                return 201, [], b""
            if method == "DELETE":
                source = relative.strip("/")
                if (owner, source) in self.files:
                    content = self.files.pop((owner, source))
                    self.file_ids.pop((owner, source), None)
                    self.file_mtimes.pop((owner, source), None)
                    name = f"{source.rsplit('/', 1)[-1]}.d{self._id()}"
                    self.trash[(owner, name)] = {"path": source, "content": content}
                    self.deleted_trash_name = name
                    return 204, [], b""
                if (owner, source) in self.folders:
                    self.folders.pop((owner, source), None)
                    return 204, [], b""
                return 404, [], b""
        if path == "/remote.php/dav/":
            if method == "SEARCH":
                return self._propfind_search(user, body)
            return 405, [], b""
        if path.startswith("/remote.php/dav/trashbin/"):
            rest = path[len("/remote.php/dav/trashbin/"):]
            owner, _, tail = rest.partition("/")
            if method == "PROPFIND" and tail == "trash":
                return self._propfind_trash(owner)
            if method == "MOVE" and tail.startswith("trash/"):
                name = urllib.parse.unquote(tail[len("trash/"):])
                item = self.trash.pop((owner, name), None)
                if item is None:
                    return 404, [], b""
                key = (owner, item["path"])
                self.files[key] = item["content"]
                self.file_ids[key] = self._id()
                return 201, [], b""
            return 404, [], b""
        if path.startswith("/remote.php/dav/versions/"):
            rest = path[len("/remote.php/dav/versions/"):]
            owner, _, tail = rest.partition("/")
            if method == "PROPFIND" and tail.startswith("versions/"):
                return self._propfind_versions(owner, tail[len("versions/"):])
            if method == "MOVE" and tail.startswith("versions/"):
                _kind, remainder = tail.split("/", 1)
                file_id, _, version = remainder.partition("/")
                version = urllib.parse.unquote(version)
                destination = urllib.parse.urlsplit(
                    self._header(headers, "Destination")
                ).path
                if destination.rpartition("/")[0] != f"/remote.php/dav/versions/{owner}/restore":
                    return 415, [], b""
                for (file_owner, file_path), items in self.versions.items():
                    if file_owner != owner or str(self.file_ids.get((file_owner, file_path))) != file_id:
                        continue
                    for name, content in items:
                        if name == version:
                            self.files[(file_owner, file_path)] = content
                            return 201, [], b""
                return 404, [], b""
            return 404, [], b""
        if path.rstrip("/") == "/remote.php/dav/systemtags":
            if method == "POST":
                data = json.loads((body or b"{}").decode("utf-8"))
                tag_id = self._id()
                self.tags[tag_id] = {
                    "name": data["name"],
                    "visible": data.get("userVisible", True),
                    "assignable": data.get("userAssignable", True),
                }
                return 201, [("Content-Location", f"/remote.php/dav/systemtags/{tag_id}")], b""
            if method == "PROPFIND":
                return self._propfind_tags()
            return 405, [], b""
        if path.startswith("/remote.php/dav/systemtags-relations/files/"):
            parts = path[len("/remote.php/dav/systemtags-relations/files/"):].split("/")
            if method == "PUT" and len(parts) == 2:
                self.tag_relations.add((int(parts[0]), int(parts[1])))
                return 201, [], b""
            if method == "DELETE" and len(parts) == 2:
                self.tag_relations.discard((int(parts[0]), int(parts[1])))
                return 204, [], b""
            return 404, [], b""
        if path.startswith("/remote.php/dav/calendars/"):
            rest = path[len("/remote.php/dav/calendars/"):]
            owner, _, tail = rest.partition("/")
            if method == "MKCALENDAR":
                self.calendars.add((owner, tail.strip("/")))
                return 201, [("Location", path)], b""
            if method == "PUT":
                calendar, _, filename = tail.partition("/")
                self.events[(owner, calendar, filename)] = bytes(body or b"")
                return 201, [], b""
            if method == "GET":
                calendar, _, filename = tail.partition("/")
                content = self.events.get((owner, calendar, filename))
                if content is None:
                    return 404, [], b""
                return 200, [], content
            return 404, [], b""
        if path.startswith("/remote.php/dav/addressbooks/users/"):
            rest = path[len("/remote.php/dav/addressbooks/users/"):]
            owner, _, tail = rest.partition("/")
            if method == "MKCOL":
                self.addressbooks.add((owner, tail.strip("/")))
                return 201, [], b""
            if method == "PUT":
                book, _, filename = tail.partition("/")
                self.contacts[(owner, book, filename)] = bytes(body or b"")
                return 201, [], b""
            if method == "GET":
                book, _, filename = tail.partition("/")
                content = self.contacts.get((owner, book, filename))
                if content is None:
                    return 404, [], b""
                return 200, [], content
            return 404, [], b""
        return 404, [], b""

    def _ocs(self, method, user, path, query, body):
        fields = urllib.parse.parse_qs((body or b"").decode("utf-8"))
        values = {key: items[0] for key, items in fields.items()}
        if path == "/ocs/v2.php/cloud/groups" and method == "POST":
            group = values.get("groupid")
            if group not in self.groups:
                self.groups[group] = set()
            return _ocs_response({})
        if path.startswith("/ocs/v2.php/cloud/groups/") and method == "GET":
            group = urllib.parse.unquote(path[len("/ocs/v2.php/cloud/groups/"):])
            if group not in self.groups:
                return 404, [], b""
            return _ocs_response({"users": sorted(self.groups[group])})
        if path == "/ocs/v2.php/cloud/users" and method == "POST":
            username = values.get("userid")
            self.users[username] = {
                "displayname": values.get("displayName", ""),
                "email": values.get("email", ""),
            }
            return _ocs_response({})
        if path.startswith("/ocs/v2.php/cloud/users/") and method == "GET":
            tail = path[len("/ocs/v2.php/cloud/users/"):]
            if tail.endswith("/groups"):
                username = urllib.parse.unquote(tail[:-len("/groups")])
                if username not in self.users:
                    return 404, [], b""
                groups = sorted(name for name, members in self.groups.items() if username in members)
                return _ocs_response({"groups": groups})
            username = urllib.parse.unquote(tail)
            if username not in self.users:
                return 404, [], b""
            data = {
                "id": username,
                "displayname": self.users[username]["displayname"],
                "display-name": self.users[username]["displayname"],
                "email": self.users[username]["email"],
                "enabled": True,
            }
            return _ocs_response(data)
        if path.startswith("/ocs/v2.php/cloud/users/") and method == "POST" and path.endswith("/groups"):
            username = urllib.parse.unquote(path[len("/ocs/v2.php/cloud/users/"):-len("/groups")])
            group = values.get("groupid")
            if username not in self.users or group not in self.groups:
                return 404, [], b""
            self.groups[group].add(username)
            return _ocs_response({})
        if path == "/ocs/v2.php/apps/files_sharing/api/v1/shares":
            if method == "POST":
                source = values["path"].lstrip("/")
                share_with = values["shareWith"]
                if (user, source) not in self.folders:
                    return 404, [], b""
                share_id = self._id()
                target = f"/{source}-shared-{share_id}"
                self.shares[share_id] = {
                    "id": share_id,
                    "owner": user,
                    "path": source,
                    "share_with": share_with,
                    "file_target": target,
                    "share_type": int(values.get("shareType", "0")),
                    "permissions": int(values.get("permissions", "31")),
                }
                return _ocs_response(dict(self.shares[share_id]))
            if method == "GET":
                shared_with_me = query.get("shared_with_me", ["false"])[0] == "true"
                shares = []
                for share in self.shares.values():
                    if shared_with_me and share["share_with"] != user:
                        continue
                    if not shared_with_me and share["owner"] != user:
                        continue
                    shares.append(dict(share))
                return _ocs_response(shares)
        return 404, [], b""

    def __call__(self, method, url, *, body=None, headers=None, username=None, password=None):
        path, query = self._path(url)
        self.calls.append((method, path, username))
        if not self._auth(username, password):
            return 401, [], b""
        if path.startswith("/ocs/"):
            return self._ocs(method, username, path, query, body)
        if path.startswith("/remote.php/dav"):
            return self._dav(method, username, path, query, body, headers or {})
        return 404, [], b""

    def lose(self, kind):
        if kind == "user":
            self.users.pop(nextcloud.USER_TWO)
        elif kind == "group":
            self.groups[nextcloud.GROUP] = set()
        elif kind == "file":
            self.files.pop((nextcloud.USER_ONE, f"{nextcloud.FOLDER}/{nextcloud.MAIN_FILE}"))
        elif kind == "moved":
            self.files.pop(
                (nextcloud.USER_ONE, f"{nextcloud.FOLDER}/{nextcloud.ARCHIVE}/{nextcloud.MOVED_FILE}")
            )
        elif kind == "copied":
            self.files.pop((nextcloud.USER_ONE, f"{nextcloud.FOLDER}/{nextcloud.COPY_FILE}"))
        elif kind == "restored":
            self.files.pop((nextcloud.USER_ONE, f"{nextcloud.FOLDER}/{nextcloud.TRASH_FILE}"))
        elif kind == "version":
            self.files[(nextcloud.USER_ONE, f"{nextcloud.FOLDER}/{nextcloud.MAIN_FILE}")] = (
                nextcloud.FILE_SECOND
            )
        elif kind == "favourite":
            self.favorites.clear()
        elif kind == "tag":
            self.tag_relations.clear()
        elif kind == "share":
            self.shares.clear()
        elif kind == "event":
            self.events.clear()
        elif kind == "contact":
            self.contacts.clear()
        else:
            raise ValueError(kind)


class NextcloudCommandTests(unittest.TestCase):
    def test_server_command_has_digest_loopback_mounts_and_no_password(self):
        args = nextcloud.nextcloud_server_command(
            "nextcloud-test", "/work/ports.conf", "/work/site.conf",
        )
        self.assertIn(IMAGE, args)
        self.assertIn("--rm", args)
        self.assertEqual(_token(args, "--pull"), "never")
        self.assertEqual(_token(args, "--network"), "host")
        self.assertEqual(_token(args, "--name"), "nextcloud-test")
        self.assertIn("PGSSLMODE=disable", args)
        self.assertIn("PGGSSENCMODE=disable", args)
        mounts = [args[index + 1] for index, item in enumerate(args) if item == "--volume"]
        self.assertEqual(
            mounts,
            [
                "/work/ports.conf:/etc/apache2/ports.conf:ro",
                "/work/site.conf:/etc/apache2/sites-available/000-default.conf:ro",
            ],
        )
        joined = " ".join(args)
        self.assertNotIn("POSTGRES_", joined)
        self.assertNotIn("NEXTCLOUD_ADMIN_", joined)
        self.assertNotIn(ADMIN_PASSWORD, joined)
        self.assertNotIn(USER_PASSWORD, joined)

    def test_installer_command_keeps_passwords_in_environment(self):
        args = nextcloud.nextcloud_install_command("nextcloud-test", 25432)
        joined = " ".join(args)
        self.assertIn("maintenance:install", joined)
        self.assertIn("--database pgsql", joined)
        self.assertIn(f"--database-name {record.DATABASE}", joined)
        self.assertIn("--database-host 127.0.0.1:25432", joined)
        self.assertIn(f"--database-user {nextcloud.NEXTCLOUD_DB_USER}", joined)
        self.assertIn("--database-pass \"$RECORD_DB_PASSWORD\"", joined)
        self.assertIn(f"--admin-user {nextcloud.ADMIN_USER}", joined)
        self.assertIn("--admin-pass \"$RECORD_ADMIN_PASSWORD\"", joined)
        self.assertIn("RECORD_DB_PASSWORD", args)
        self.assertIn("RECORD_ADMIN_PASSWORD", args)
        self.assertNotIn("db-secret", joined)
        self.assertNotIn("admin-secret", joined)
        self.assertEqual(
            nextcloud.nextcloud_install_env("db-secret", "admin-secret"),
            {"RECORD_DB_PASSWORD": "db-secret", "RECORD_ADMIN_PASSWORD": "admin-secret"},
        )
        policy = nextcloud.nextcloud_password_policy_command("nextcloud-test")
        policy_joined = " ".join(policy)
        self.assertIn("password_policy", policy)
        self.assertIn("enforceHaveIBeenPwned", policy)
        self.assertIn("--value=0", policy)
        self.assertNotIn("secret", policy_joined)

    def test_psql_command_keeps_passwords_in_environment(self):
        args = nextcloud.nextcloud_database_command(25432)
        self.assertIn("--rm", args)
        self.assertEqual(_token(args, "--pull"), "never")
        self.assertEqual(_token(args, "--network"), "host")
        self.assertEqual(_token(args, "--entrypoint"), "sh")
        self.assertEqual(args[-3:-1], [record.POSTGRES_IMAGE, "-c"])
        self.assertIn("PGPASSWORD", args)
        self.assertIn("RECORD_DB_PASSWORD", args)
        joined = " ".join(args)
        client, statements = args[-1].split("<<'SQL'\n")
        self.assertEqual(
            client.split(),
            [
                "psql", "--no-psqlrc", "--set", "ON_ERROR_STOP=1",
                "--host", "127.0.0.1", "--port", "25432",
                "--username", "postgres", "--dbname", record.DATABASE,
            ],
        )
        self.assertEqual(
            statements.splitlines(),
            [
                "\\getenv nextcloud_password RECORD_DB_PASSWORD",
                "CREATE ROLE nextcloud LOGIN NOCREATEDB NOCREATEROLE"
                " PASSWORD :'nextcloud_password';",
                f"ALTER DATABASE {record.DATABASE} OWNER TO nextcloud;",
                "SQL",
            ],
        )
        self.assertNotIn("db-secret", joined)
        self.assertNotIn("role-secret", joined)
        self.assertEqual(
            nextcloud.nextcloud_database_env("db-secret", "role-secret"),
            {"PGPASSWORD": "db-secret", "RECORD_DB_PASSWORD": "role-secret"},
        )


class NextcloudSettingsTests(unittest.TestCase):
    def test_apache_files_listen_only_on_loopback_and_port(self):
        ports = nextcloud.nextcloud_apache_ports(18080)
        site = nextcloud.nextcloud_apache_site(18080)
        self.assertEqual(ports, "Listen 127.0.0.1:18080\n")
        self.assertNotIn("Listen 80", ports)
        self.assertNotIn("0.0.0.0", ports)
        self.assertIn("<VirtualHost 127.0.0.1:18080>", site)
        self.assertIn("DocumentRoot /var/www/html", site)
        self.assertNotIn("*:", site)

    def test_settings_switch_off_each_network_and_sample_source(self):
        text = nextcloud.nextcloud_config_php()
        cases = [
            ("internet", "'has_internet_connection' => false"),
            ("app store", "'appstoreenabled' => false"),
            ("update check", "'updatechecker' => false"),
            ("lookup server", "'lookup_server' => ''"),
            ("proxy", "'proxy' => '127.0.0.1:9'"),
            ("trusted domains", "'trusted_domains' => array('127.0.0.1')"),
            ("skeleton", "'skeletondirectory' => ''"),
            ("template", "'templatedirectory' => ''"),
            ("mail", "'mail_smtpmode' => 'null'"),
            ("mail host", "'mail_smtphost' => ''"),
        ]
        for name, line in cases:
            with self.subTest(name=name):
                self.assertIn(line, text)


class NextcloudExerciseTests(unittest.TestCase):
    def exercised(self):
        fake = FakeNextcloud()
        created = nextcloud.exercise_nextcloud(
            BASE, fake, admin_password=ADMIN_PASSWORD, password=USER_PASSWORD,
        )
        nextcloud._verify_nextcloud(
            BASE, fake, admin_password=ADMIN_PASSWORD,
            password=USER_PASSWORD, created=created,
        )
        return fake, created

    def test_fake_goes_through_exercise_and_verify_with_nonfixed_ids(self):
        fake, created = self.exercised()
        ids = [
            created["file_id"],
            created["version"],
            created["trash_item"],
            created["tag_id"],
            created["share_id"],
        ]
        for value in ids:
            with self.subTest(value=value):
                self.assertNotIn(str(value), {"1", "2", "3"})
        for value in (created["file_id"], created["tag_id"], created["share_id"]):
            self.assertGreater(int(value), 100)
        self.assertGreater(int(created["version"]), 100)
        self.assertEqual(
            created["file_id"],
            str(fake.file_ids[
                (nextcloud.USER_ONE, f"{nextcloud.FOLDER}/{nextcloud.MAIN_FILE}")
            ]),
        )
        self.assertEqual(
            created["version"],
            fake.versions[
                (nextcloud.USER_ONE, f"{nextcloud.FOLDER}/{nextcloud.MAIN_FILE}")
            ][0][0],
        )
        self.assertEqual(created["trash_item"], fake.deleted_trash_name)
        self.assertEqual(created["tag_id"], str(next(iter(fake.tags))))
        share = next(iter(fake.shares.values()))
        self.assertEqual(created["share_id"], str(share["id"]))
        self.assertEqual(created["share_target"], share["file_target"])
        self.assertTrue(
            any(method == "POST" and path == "/ocs/v2.php/apps/files_sharing/api/v1/shares"
                for method, path, _ in fake.calls)
        )
        self.assertTrue(
            any(method == "SEARCH" for method, _, _ in fake.calls)
        )

    def test_verify_fails_when_each_kind_is_lost(self):
        cases = [
            ("user", "Nextcloud user did not survive restart"),
            ("group", "Nextcloud group did not survive restart"),
            ("file", "Nextcloud file did not survive restart"),
            ("moved", "Nextcloud moved file did not survive restart"),
            ("copied", "Nextcloud copied file did not survive restart"),
            ("restored", "Nextcloud restored file did not survive restart"),
            ("version", "Nextcloud restored version did not survive restart"),
            ("favourite", "Nextcloud favourite did not survive restart"),
            ("tag", "Nextcloud tag did not survive restart"),
            ("share", "Nextcloud share did not survive restart"),
            ("event", "Nextcloud event did not survive restart"),
            ("contact", "Nextcloud contact did not survive restart"),
        ]
        for kind, message in cases:
            with self.subTest(kind=kind):
                fake, created = self.exercised()
                fake.lose(kind)
                with self.assertRaisesRegex(RuntimeError, message):
                    nextcloud._verify_nextcloud(
                        BASE, fake, admin_password=ADMIN_PASSWORD,
                        password=USER_PASSWORD, created=created,
                    )


class NextcloudWaitTests(unittest.TestCase):
    def test_wait_reads_installed_and_maintenance_from_status(self):
        response = (200, [], b'{"installed": true, "maintenance": false}')
        with mock.patch.object(record, "_container_running", return_value=True), \
                mock.patch.object(record, "_raw_request", return_value=response) as request:
            nextcloud._wait_nextcloud(BASE, "nextcloud-test", True)
        request.assert_called_once_with("GET", BASE + "/status.php")
        response = (200, [], b'{"installed": false, "maintenance": true}')
        with mock.patch.object(record, "_container_running", return_value=True), \
                mock.patch.object(record, "_raw_request", return_value=response):
            nextcloud._wait_nextcloud(BASE, "nextcloud-test", False)


class NextcloudServerTests(unittest.TestCase):
    def test_failing_wait_still_stops_container(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(
            record, "_command",
        ), mock.patch.object(
            nextcloud, "_wait_nextcloud", side_effect=RuntimeError("not ready"),
        ), mock.patch.object(record, "_stop_container") as stop, mock.patch.object(
            record, "_free_port", return_value=18080,
        ):
            with self.assertRaises(RuntimeError):
                with nextcloud.nextcloud_server(25432, tmp):
                    pass
        stop.assert_called_once()
        self.assertTrue(stop.call_args.args[0].startswith("tenax-apps-nextcloud-"))

    def test_address_is_checked_after_start_and_restart(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(
            record, "_command",
        ), mock.patch.object(nextcloud, "_wait_nextcloud"), mock.patch.object(
            record, "_require_loopback",
        ) as check, mock.patch.object(record, "_free_port", return_value=18080):
            with nextcloud.nextcloud_server(25432, tmp) as (base, _name, restart):
                self.assertEqual(base, BASE)
                check.assert_called_once_with("Nextcloud", 18080)
                restart()
                self.assertEqual(check.call_count, 2)
                self.assertEqual(check.call_args, mock.call("Nextcloud", 18080))


class NextcloudSubcommandTests(unittest.TestCase):
    def test_record_main_calls_nextcloud_driver(self):
        with mock.patch.object(nextcloud, "record_nextcloud") as driver:
            status = record.main(["nextcloud", "--out", "out.wire.gz"])
        self.assertEqual(status, 0)
        driver.assert_called_once_with("out.wire.gz")


if __name__ == "__main__":
    unittest.main()
