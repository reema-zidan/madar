import hashlib
import hmac
import ipaddress
import json
import mimetypes
import os
import re
import secrets
import sqlite3
import threading
import time
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parent
DATABASE_PATH = ROOT / "db" / "madar-tech.db"
SCHEMA_PATH = ROOT / "db" / "01_create_database.sql"
MAX_JSON_SIZE = 2 * 1024 * 1024
PASSWORD_HASH_ITERATIONS = 600000
SESSION_TTL_SECONDS = 8 * 60 * 60
LOGIN_ATTEMPT_WINDOW_SECONDS = 15 * 60
MAX_LOGIN_ATTEMPTS = 5
SESSIONS = {}
LOGIN_ATTEMPTS = {}
AUTH_LOCK = threading.Lock()
VALID_ROLES = ("admin", "editor", "member")
VALID_STATUSES = ("active", "inactive")
ROLE_SETTING_WRITES = {
    "admin": {"content", "sections", "media"},
    "editor": {"content", "sections", "media"},
    "member": set(),
}
THEME_SETTING_KEYS = {"primaryColor", "accentColor", "backgroundColor", "fontFamily"}
SETTING_COLUMNS = {
    "content": ("site_content", "content_json"),
    "sections": ("section_settings", "settings_json"),
    "media": ("media_settings", "settings_json"),
}


class RequestBodyError(Exception):
    def __init__(self, message, status):
        super().__init__(message)
        self.status = status


def connect_database():
    connection = sqlite3.connect(DATABASE_PATH, timeout=5)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 5000")
    return connection


def initialize_database():
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with connect_database() as connection:
        connection.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        user_columns = {
            row["name"] for row in connection.execute("PRAGMA table_info(users)")
        }
        if "password_hash" not in user_columns:
            connection.execute("ALTER TABLE users ADD COLUMN password_hash TEXT")


def hash_password(password):
    salt = secrets.token_bytes(16)
    password_hash = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PASSWORD_HASH_ITERATIONS
    )
    return "pbkdf2_sha256${}${}${}".format(
        PASSWORD_HASH_ITERATIONS,
        salt.hex(),
        password_hash.hex(),
    )


DUMMY_PASSWORD_HASH = hash_password(secrets.token_urlsafe(32))


def verify_password(password, encoded_hash):
    try:
        algorithm, iterations, salt_hex, hash_hex = encoded_hash.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        iterations = int(iterations)
        if not 100000 <= iterations <= 1000000:
            return False
        expected = bytes.fromhex(hash_hex)
        actual = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), iterations
        )
        return hmac.compare_digest(actual, expected)
    except (AttributeError, TypeError, ValueError):
        return False


def valid_email(value):
    return (
        isinstance(value, str)
        and len(value) <= 320
        and re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value.strip()) is not None
    )


def valid_password(value):
    return isinstance(value, str) and 12 <= len(value) <= 128


class MadarRequestHandler(BaseHTTPRequestHandler):
    server_version = "MadarTechPython/1.0"

    def do_GET(self):
        self._handle_request("GET")

    def do_HEAD(self):
        self._handle_request("HEAD")

    def do_PUT(self):
        self._handle_request("PUT")

    def do_POST(self):
        self._handle_request("POST")

    def do_DELETE(self):
        self._handle_request("DELETE")

    def _handle_request(self, method):
        path = unquote(urlsplit(self.path).path)

        if path.startswith("/db/") or path == "/db":
            self.send_error(404)
            return

        if path.startswith("/api/"):
            self._handle_api(method, path)
            return

        if method not in ("GET", "HEAD"):
            self.send_error(404)
            return

        self._serve_file(path, method == "HEAD")

    def _handle_api(self, method, path):
        parts = path.strip("/").split("/")
        try:
            if path == "/api/auth/session" and method == "GET":
                self._get_auth_session()
                return
            if path == "/api/auth/setup" and method == "POST":
                self._post_auth_setup()
                return
            if path == "/api/auth/login" and method == "POST":
                self._post_auth_login()
                return
            if path == "/api/auth/logout" and method == "POST":
                self._post_auth_logout()
                return
            if path == "/api/users/me" and method == "GET":
                self._get_user_profile()
                return
            if path == "/api/users/me" and method == "PUT":
                self._put_user_profile()
                return

            if len(parts) == 3 and parts[:2] == ["api", "settings"]:
                kind = parts[2]
                if kind not in SETTING_COLUMNS:
                    self._send_json({"error": "Unknown setting type"}, 404, method)
                elif method == "GET":
                    self._get_settings(kind)
                elif method == "PUT":
                    auth = self._require_roles(
                        {"admin", "editor"} if kind in ROLE_SETTING_WRITES["editor"] else {"admin"},
                        require_csrf=True,
                    )
                    if not auth:
                        return
                    self._put_settings(kind, auth["user"])
                else:
                    self.send_error(404)
                return

            if path == "/api/courses" and method == "GET":
                self._get_catalog("courses")
                return
            if path == "/api/services" and method == "GET":
                self._get_catalog("services")
                return
            if path == "/api/inquiries" and method == "GET":
                self._get_inquiries()
                return
            if path == "/api/inquiries" and method == "POST":
                self._post_inquiry()
                return
            if path == "/api/users" and method in ("GET", "POST"):
                if method == "GET":
                    self._get_users()
                else:
                    self._post_user()
                return
            if len(parts) == 3 and parts[:2] == ["api", "users"]:
                if not parts[2].isdigit():
                    self._send_json({"error": "Invalid user ID"}, 400, method)
                elif method == "PUT":
                    self._put_user(int(parts[2]))
                elif method == "DELETE":
                    self._delete_user(int(parts[2]))
                else:
                    self.send_error(404)
                return
            self.send_error(404)
        except RequestBodyError as error:
            self._send_json({"error": str(error)}, error.status, method)
        except sqlite3.Error as error:
            self.log_error("Database operation failed: %s", error)
            self._send_json({"error": "Database operation failed"}, 500, method)

    def _get_settings(self, kind):
        table, column = SETTING_COLUMNS[kind]
        with connect_database() as connection:
            row = connection.execute(
                "SELECT {0} AS value FROM {1} WHERE id = 1".format(column, table)
            ).fetchone()
        if row is None:
            value = {}
        else:
            try:
                value = json.loads(row["value"])
            except (TypeError, ValueError):
                value = {}
            if not isinstance(value, (dict, list)):
                value = {}
        self._send_json(value)

    def _put_settings(self, kind, user):
        body = self._read_json()
        if not isinstance(body, dict):
            self._send_json({"error": "Settings must be a JSON object"}, 400)
            return

        if kind == "content" and user["role"] == "editor":
            with connect_database() as connection:
                row = connection.execute(
                    "SELECT content_json FROM site_content WHERE id = 1"
                ).fetchone()
            try:
                existing = json.loads(row["content_json"]) if row else {}
            except (TypeError, ValueError):
                existing = {}
            if any(body.get(key) != existing.get(key) for key in THEME_SETTING_KEYS):
                self._send_json({"error": "Theme settings require administrator access"}, 403)
                return

        table, column = SETTING_COLUMNS[kind]
        encoded = json.dumps(body, ensure_ascii=False)
        with connect_database() as connection:
            connection.execute(
                "INSERT INTO {0} (id, {1}) VALUES (1, ?) "
                "ON CONFLICT(id) DO UPDATE SET {1} = excluded.{1}, "
                "updated_at = CURRENT_TIMESTAMP".format(table, column),
                (encoded,),
            )
        self._send_json(body)

    def _get_catalog(self, table):
        with connect_database() as connection:
            rows = connection.execute(
                "SELECT id, title, description, sort_order, is_active "
                "FROM {0} WHERE is_active = TRUE ORDER BY sort_order, id".format(table)
            ).fetchall()
        self._send_json([dict(row) for row in rows])

    def _get_inquiries(self):
        if not self._require_roles({"admin"}):
            return
        with connect_database() as connection:
            rows = connection.execute(
                "SELECT id, name, email, phone, message, status, created_at "
                "FROM inquiries ORDER BY created_at DESC"
            ).fetchall()
        self._send_json([dict(row) for row in rows])

    def _get_users(self):
        if not self._require_admin():
            return
        with connect_database() as connection:
            rows = connection.execute(
                "SELECT id, name, email, role, status, created_at "
                "FROM users ORDER BY id"
            ).fetchall()
        self._send_json([dict(row) for row in rows])

    def _get_user_profile(self):
        auth = self._require_roles(set(VALID_ROLES))
        if not auth:
            return
        self._send_json(
            {key: auth["user"][key] for key in ("id", "name", "email", "role")}
        )

    def _put_user_profile(self):
        auth = self._require_roles(set(VALID_ROLES), require_csrf=True)
        if not auth:
            return
        body = self._read_json()
        if not isinstance(body, dict) or set(body) - {
            "name", "email", "password", "current_password"
        }:
            self._send_json({"error": "Only your name, email, and password can be changed"}, 400)
            return

        name = body.get("name")
        email = body.get("email")
        password = body.get("password", "")
        if not isinstance(name, str) or not name.strip() or len(name.strip()) > 255:
            self._send_json({"error": "Name is required and must be at most 255 characters"}, 400)
            return
        if not valid_email(email):
            self._send_json({"error": "A valid email address is required"}, 400)
            return
        if password and not valid_password(password):
            self._send_json({"error": "Password must be 12-128 characters"}, 400)
            return
        if password and not verify_password(
            body.get("current_password"), auth["password_hash"]
        ):
            self._send_json({"error": "Current password is incorrect"}, 403)
            return

        try:
            with connect_database() as connection:
                if password:
                    connection.execute(
                        "UPDATE users SET name = ?, email = ?, password_hash = ? WHERE id = ?",
                        (
                            name.strip(),
                            email.strip().lower(),
                            hash_password(password),
                            auth["user"]["id"],
                        ),
                    )
                else:
                    connection.execute(
                        "UPDATE users SET name = ?, email = ? WHERE id = ?",
                        (name.strip(), email.strip().lower(), auth["user"]["id"]),
                    )
                row = connection.execute(
                    "SELECT id, name, email, role FROM users WHERE id = ?",
                    (auth["user"]["id"],),
                ).fetchone()
        except sqlite3.IntegrityError:
            self._send_json({"error": "Email address is already in use"}, 409)
            return

        if password:
            self._revoke_user_sessions(auth["user"]["id"])
        self._send_json({"user": dict(row), "passwordChanged": bool(password)})

    def _get_auth_session(self):
        with connect_database() as connection:
            configured = connection.execute(
                "SELECT 1 FROM users WHERE role = 'admin' "
                "AND password_hash IS NOT NULL LIMIT 1"
            ).fetchone() is not None

        session = self._get_session()
        if not session:
            self._send_json(
                {"setupRequired": not configured, "authenticated": False}
            )
            return

        with connect_database() as connection:
            user = connection.execute(
                "SELECT id, name, email, role FROM users "
                "WHERE id = ? AND status = 'active'",
                (session["user_id"],),
            ).fetchone()
        if user is None:
            self._drop_session()
            self._send_json(
                {"setupRequired": not configured, "authenticated": False}
            )
            return

        self._send_json(
            {
                "setupRequired": False,
                "authenticated": True,
                "user": dict(user),
                "csrfToken": session["csrf_token"],
            }
        )

    def _post_auth_setup(self):
        try:
            is_local = ipaddress.ip_address(self.client_address[0]).is_loopback
        except ValueError:
            is_local = False
        if not is_local or not self._same_origin():
            self._send_json({"error": "Local setup access required"}, 403)
            return

        body = self._read_json()
        if not isinstance(body, dict):
            body = {}
        name = body.get("name", "").strip() if isinstance(body.get("name"), str) else ""
        email = body.get("email", "").strip().lower() if isinstance(body.get("email"), str) else ""
        password = body.get("password")
        if not name or len(name) > 255 or not valid_email(email) or not valid_password(password):
            self._send_json(
                {"error": "Name, valid email, and a 12-128 character password are required"},
                400,
            )
            return

        try:
            with connect_database() as connection:
                connection.execute("BEGIN IMMEDIATE")
                configured = connection.execute(
                    "SELECT 1 FROM users WHERE role = 'admin' "
                    "AND password_hash IS NOT NULL LIMIT 1"
                ).fetchone()
                if configured:
                    self._send_json({"error": "Administrator setup is already complete"}, 409)
                    return

                admin = connection.execute(
                    "SELECT id FROM users WHERE role = 'admin' "
                    "AND password_hash IS NULL ORDER BY id LIMIT 1"
                ).fetchone()
                encoded_password = hash_password(password)
                if admin:
                    connection.execute(
                        "UPDATE users SET name = ?, email = ?, status = 'active', "
                        "password_hash = ? WHERE id = ?",
                        (name, email, encoded_password, admin["id"]),
                    )
                    user_id = admin["id"]
                else:
                    cursor = connection.execute(
                        "INSERT INTO users (name, email, role, status, password_hash) "
                        "VALUES (?, ?, 'admin', 'active', ?)",
                        (name, email, encoded_password),
                    )
                    user_id = cursor.lastrowid
        except sqlite3.IntegrityError:
            self._send_json({"error": "Email address is already in use"}, 409)
            return

        self._create_session(user_id)

    def _post_auth_login(self):
        client_ip = self.client_address[0]
        now = time.monotonic()
        with AUTH_LOCK:
            attempts = [
                attempt
                for attempt in LOGIN_ATTEMPTS.get(client_ip, [])
                if now - attempt < LOGIN_ATTEMPT_WINDOW_SECONDS
            ]
            LOGIN_ATTEMPTS[client_ip] = attempts
            if len(attempts) >= MAX_LOGIN_ATTEMPTS:
                self._send_json({"error": "Too many login attempts"}, 429)
                return

        body = self._read_json()
        if not isinstance(body, dict):
            body = {}
        email = body.get("email")
        password = body.get("password")
        if isinstance(email, str):
            email = email.strip().lower()

        user = None
        valid_password_input = isinstance(password, str) and 1 <= len(password) <= 128
        if valid_email(email) and valid_password_input:
            with connect_database() as connection:
                user = connection.execute(
                    "SELECT id, password_hash FROM users "
                    "WHERE email = ? AND status = 'active'",
                    (email,),
                ).fetchone()

        encoded_hash = (
            user["password_hash"]
            if user and user["password_hash"]
            else DUMMY_PASSWORD_HASH
        )
        password_to_check = password if valid_password_input else ""
        password_matches = verify_password(password_to_check, encoded_hash)
        if not valid_password_input or not user or not password_matches:
            with AUTH_LOCK:
                LOGIN_ATTEMPTS.setdefault(client_ip, []).append(time.monotonic())
            self._send_json({"error": "Invalid email or password"}, 401)
            return

        with AUTH_LOCK:
            LOGIN_ATTEMPTS.pop(client_ip, None)
        self._create_session(user["id"])

    def _post_auth_logout(self):
        auth = self._require_roles(set(VALID_ROLES), require_csrf=True)
        if not auth:
            return
        self._drop_session()
        self._send_json(
            {"authenticated": False},
            headers={"Set-Cookie": self._session_cookie("", 0)},
        )

    def _post_user(self):
        session = self._require_admin(require_csrf=True)
        if not session:
            return
        body = self._read_json()
        values = self._validated_user(body, require_password=True)
        if isinstance(values, dict):
            status = values.pop("status")
            self._send_json(values, status, self.command)
            return

        try:
            with connect_database() as connection:
                cursor = connection.execute(
                    "INSERT INTO users (name, email, role, status, password_hash) "
                    "VALUES (?, ?, ?, ?, ?)",
                    values[:4] + (hash_password(values[4]),),
                )
                user_id = cursor.lastrowid
                row = connection.execute(
                    "SELECT id, name, email, role, status, created_at "
                    "FROM users WHERE id = ?",
                    (user_id,),
                ).fetchone()
        except sqlite3.IntegrityError:
            self._send_json({"error": "Email address is already in use"}, 409)
            return
        self._send_json(dict(row), 201)

    def _put_user(self, user_id):
        session = self._require_admin(require_csrf=True)
        if not session:
            return
        body = self._read_json()
        values = self._validated_user(body, require_password=False)
        if isinstance(values, dict):
            status = values.pop("status")
            self._send_json(values, status, self.command)
            return

        name, email, role, status, password = values
        with connect_database() as connection:
            connection.execute("BEGIN IMMEDIATE")
            current = connection.execute(
                "SELECT id, role, status, password_hash FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()
            if current is None:
                self._send_json({"error": "User not found"}, 404)
                return

            if (
                current["id"] == session["user_id"]
                and password
                and not verify_password(body.get("current_password"), current["password_hash"])
            ):
                self._send_json({"error": "Current password is incorrect"}, 403)
                return

            is_last_active_admin = (
                current["role"] == "admin"
                and current["status"] == "active"
                and current["password_hash"] is not None
                and (role != "admin" or status != "active")
            )
            if is_last_active_admin:
                admins = connection.execute(
                    "SELECT COUNT(*) FROM users WHERE role = 'admin' "
                    "AND status = 'active' AND password_hash IS NOT NULL"
                ).fetchone()[0]
                if admins <= 1:
                    self._send_json(
                        {"error": "Cannot deactivate or demote the last active administrator"},
                        409,
                    )
                    return

            if role == "admin" and current["password_hash"] is None and not password:
                    self._send_json(
                        {"error": "An administrator account must have a password"}, 400
                    )
                    return

            try:
                if password:
                    connection.execute(
                        "UPDATE users SET name = ?, email = ?, role = ?, status = ?, "
                        "password_hash = ? WHERE id = ?",
                        (name, email, role, status, hash_password(password), user_id),
                    )
                else:
                    connection.execute(
                        "UPDATE users SET name = ?, email = ?, role = ?, status = ? "
                        "WHERE id = ?",
                        (name, email, role, status, user_id),
                    )
            except sqlite3.IntegrityError:
                self._send_json({"error": "Email address is already in use"}, 409)
                return

            row = connection.execute(
                "SELECT id, name, email, role, status, created_at "
                "FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()
        if (
            password
            or role != current["role"]
            or status != current["status"]
        ):
            self._revoke_user_sessions(user_id)
        self._send_json(dict(row))

    def _delete_user(self, user_id):
        session = self._require_admin(require_csrf=True)
        if not session:
            return
        if user_id == session["user_id"]:
            self._send_json({"error": "You cannot delete your own account"}, 409)
            return

        with connect_database() as connection:
            connection.execute("BEGIN IMMEDIATE")
            user = connection.execute(
                "SELECT id, role, status, password_hash FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()
            if user is None:
                self._send_json({"error": "User not found"}, 404)
                return
            if (
                user["role"] == "admin"
                and user["status"] == "active"
                and user["password_hash"] is not None
            ):
                admins = connection.execute(
                    "SELECT COUNT(*) FROM users WHERE role = 'admin' "
                    "AND status = 'active' AND password_hash IS NOT NULL"
                ).fetchone()[0]
                if admins <= 1:
                    self._send_json(
                        {"error": "Cannot delete the last active administrator"}, 409
                    )
                    return
            connection.execute("DELETE FROM users WHERE id = ?", (user_id,))
        self._revoke_user_sessions(user_id)
        self._send_json({"deleted": True})

    def _validated_user(self, body, require_password):
        if not isinstance(body, dict):
            return {"error": "A JSON object is required", "status": 400}
        name = body.get("name")
        email = body.get("email")
        role = body.get("role")
        status = body.get("status")
        password = body.get("password", "")
        if not isinstance(name, str) or not name.strip() or len(name.strip()) > 255:
            return {"error": "Name is required and must be at most 255 characters", "status": 400}
        if not valid_email(email):
            return {"error": "A valid email address is required", "status": 400}
        if role not in VALID_ROLES or status not in VALID_STATUSES:
            return {"error": "Invalid role or status", "status": 400}
        if require_password and not valid_password(password):
            return {"error": "Password must be 12-128 characters", "status": 400}
        if password and not valid_password(password):
            return {"error": "Password must be 12-128 characters", "status": 400}
        return (
            name.strip(),
            email.strip().lower(),
            role,
            status,
            password,
        )

    def _get_session(self):
        try:
            cookies = SimpleCookie(self.headers.get("Cookie", ""))
            morsel = cookies.get("madar_session")
        except CookieError:
            return None
        if not morsel:
            return None
        token = morsel.value
        with AUTH_LOCK:
            session = SESSIONS.get(token)
            if session and session["expires_at"] <= time.monotonic():
                SESSIONS.pop(token, None)
                return None
            return session

    def _drop_session(self):
        try:
            cookies = SimpleCookie(self.headers.get("Cookie", ""))
            morsel = cookies.get("madar_session")
        except CookieError:
            morsel = None
        if morsel:
            with AUTH_LOCK:
                SESSIONS.pop(morsel.value, None)

    @staticmethod
    def _revoke_user_sessions(user_id):
        with AUTH_LOCK:
            for token in [
                key for key, value in SESSIONS.items() if value["user_id"] == user_id
            ]:
                SESSIONS.pop(token, None)

    def _require_admin(self, require_csrf=False):
        auth = self._require_roles({"admin"}, require_csrf)
        return auth["session"] if auth else None

    def _require_roles(self, roles, require_csrf=False):
        session = self._get_session()
        if not session:
            self._send_json({"error": "Authentication required"}, 401)
            return None
        if require_csrf and not self._valid_csrf(session):
            self._send_json({"error": "Invalid CSRF token or request origin"}, 403)
            return None

        with connect_database() as connection:
            user = connection.execute(
                "SELECT id, name, email, role, password_hash FROM users "
                "WHERE id = ? AND status = 'active'",
                (session["user_id"],),
            ).fetchone()
        if user is None:
            self._send_json({"error": "Authentication required"}, 401)
            return None
        if user["role"] not in roles:
            self._send_json({"error": "Insufficient permissions"}, 403)
            return None
        return {"session": session, "user": dict(user), "password_hash": user["password_hash"]}

    def _valid_csrf(self, session):
        origin = self.headers.get("Origin")
        if origin and not self._same_origin():
            return False
        supplied = self.headers.get("X-CSRF-Token", "")
        return bool(supplied) and hmac.compare_digest(supplied, session["csrf_token"])

    def _same_origin(self):
        origin = self.headers.get("Origin")
        if not origin:
            return False
        try:
            parsed = urlsplit(origin)
        except ValueError:
            return False
        return (
            parsed.scheme in ("http", "https")
            and bool(parsed.netloc)
            and parsed.netloc.lower() == self.headers.get("Host", "").lower()
        )

    def _create_session(self, user_id):
        token = secrets.token_urlsafe(32)
        csrf_token = secrets.token_urlsafe(32)
        expires_at = time.monotonic() + SESSION_TTL_SECONDS
        with AUTH_LOCK:
            now = time.monotonic()
            for old_token in [
                key for key, value in SESSIONS.items() if value["expires_at"] <= now
            ]:
                SESSIONS.pop(old_token, None)
            SESSIONS[token] = {
                "user_id": user_id,
                "csrf_token": csrf_token,
                "expires_at": expires_at,
            }
        with connect_database() as connection:
            user = connection.execute(
                "SELECT id, name, email, role FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()
        self._send_json(
            {
                "authenticated": True,
                "user": dict(user),
                "csrfToken": csrf_token,
            },
            headers={"Set-Cookie": self._session_cookie(token, SESSION_TTL_SECONDS)},
        )

    @staticmethod
    def _session_cookie(token, max_age):
        parts = [
            "madar_session={}".format(token),
            "Path=/",
            "HttpOnly",
            "SameSite=Strict",
            "Max-Age={}".format(max_age),
        ]
        if os.environ.get("COOKIE_SECURE", "").lower() == "true":
            parts.append("Secure")
        return "; ".join(parts)

    def _post_inquiry(self):
        body = self._read_json()
        if not isinstance(body, dict):
            body = {}
        fields = [body.get(key) for key in ("name", "email", "phone", "message")]
        if not all(isinstance(value, str) and value.strip() for value in fields):
            self._send_json(
                {"error": "Name, email, phone, and message are required"}, 400
            )
            return

        with connect_database() as connection:
            cursor = connection.execute(
                "INSERT INTO inquiries (name, email, phone, message) "
                "VALUES (?, ?, ?, ?)",
                tuple(value.strip() for value in fields),
            )
            inquiry_id = cursor.lastrowid
        self._send_json({"id": inquiry_id}, 201)

    def _read_json(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            raise RequestBodyError("Invalid Content-Length", 400)
        if length < 0:
            raise RequestBodyError("Invalid Content-Length", 400)
        if length > MAX_JSON_SIZE:
            raise RequestBodyError("Request body too large", 413)
        try:
            raw_body = self.rfile.read(length)
            if not raw_body:
                return None
            return json.loads(raw_body.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            raise RequestBodyError("Invalid JSON body", 400)

    def _serve_file(self, url_path, head_only):
        relative_path = url_path.lstrip("/") or "index.html"
        file_path = (ROOT / relative_path).resolve()
        try:
            file_path.relative_to(ROOT)
        except ValueError:
            self.send_error(404)
            return
        if file_path.is_dir():
            file_path = file_path / "index.html"
        if not file_path.is_file():
            if url_path.startswith("/dashboard/") and file_path.suffix.lower() == ".html":
                self._serve_dashboard_error_page(head_only)
                return
            self.send_error(404)
            return

        content = file_path.read_bytes()
        content_type, _ = mimetypes.guess_type(str(file_path))
        if content_type is None:
            content_type = "application/octet-stream"
        if content_type.startswith("text/") or content_type in (
            "application/javascript",
            "application/json",
        ):
            content_type += "; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        if not head_only:
            self.wfile.write(content)

    def _serve_dashboard_error_page(self, head_only):
        error_page = ROOT / "dashboard" / "error.html"
        content = error_page.read_bytes()
        self.send_response(404)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if not head_only:
            self.wfile.write(content)

    def _send_json(self, value, status=200, method=None, headers=None):
        body = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for name, header_value in (headers or {}).items():
            self.send_header(name, header_value)
        self.end_headers()
        if method != "HEAD":
            self.wfile.write(body)


def main():
    initialize_database()
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "3000"))
    server = ThreadingHTTPServer((host, port), MadarRequestHandler)
    print("Madar Tech is running at http://{0}:{1}".format(host, port), flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
