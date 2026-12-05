import http.cookies
import contextlib
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

import server


class UserManagementTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_database_path = server.DATABASE_PATH
        self.original_hash_iterations = server.PASSWORD_HASH_ITERATIONS
        self.original_dummy_hash = server.DUMMY_PASSWORD_HASH
        server.DATABASE_PATH = Path(self.temp_dir.name) / "test.db"
        server.PASSWORD_HASH_ITERATIONS = 100000
        server.DUMMY_PASSWORD_HASH = server.hash_password("test-only-dummy-password")
        server.SESSIONS.clear()
        server.LOGIN_ATTEMPTS.clear()
        server.initialize_database()
        self.httpd = server.ThreadingHTTPServer(
            ("127.0.0.1", 0), server.MadarRequestHandler
        )
        self.thread = threading.Thread(target=self.httpd.serve_forever)
        self.thread.start()
        self.origin = "http://127.0.0.1:{}".format(self.httpd.server_address[1])
        self.cookie = ""
        self.csrf_token = ""

    def tearDown(self):
        self.httpd.shutdown()
        self.thread.join()
        self.httpd.server_close()
        server.DATABASE_PATH = self.original_database_path
        server.PASSWORD_HASH_ITERATIONS = self.original_hash_iterations
        server.DUMMY_PASSWORD_HASH = self.original_dummy_hash
        server.SESSIONS.clear()
        server.LOGIN_ATTEMPTS.clear()
        self.temp_dir.cleanup()

    def request(self, path, method="GET", body=None, csrf=True, origin=None):
        headers = {}
        if body is not None:
            headers["Content-Type"] = "application/json"
        if self.cookie:
            headers["Cookie"] = self.cookie
        if csrf and self.csrf_token:
            headers["X-CSRF-Token"] = self.csrf_token
        if method not in ("GET", "HEAD"):
            headers["Origin"] = origin or self.origin
        encoded_body = json.dumps(body).encode("utf-8") if body is not None else None
        request = urllib.request.Request(
            self.origin + path, data=encoded_body, headers=headers, method=method
        )
        try:
            response = urllib.request.urlopen(request)
        except urllib.error.HTTPError as error:
            response = error
        payload = response.read()
        set_cookie = response.headers.get("Set-Cookie")
        if set_cookie:
            cookies = http.cookies.SimpleCookie()
            cookies.load(set_cookie)
            self.cookie = cookies["madar_session"].OutputString()
        data = json.loads(payload.decode("utf-8")) if payload else None
        return response.status, data

    def setup_admin(self):
        status, session = self.request(
            "/api/auth/setup",
            method="POST",
            body={
                "name": "Local Admin",
                "email": "admin@madartech.local",
                "password": "Correct-Horse-Battery-1",
            },
            csrf=False,
        )
        self.assertEqual(status, 200)
        self.csrf_token = session["csrfToken"]
        return session

    def create_account(self, role, status="active"):
        password = "Account-Password-123"
        with contextlib.closing(server.connect_database()) as connection:
            next_id = connection.execute(
                "SELECT COALESCE(MAX(id), 0) + 1 FROM users"
            ).fetchone()[0]
            email = "{}-{}@madartech.local".format(role, next_id)
            cursor = connection.execute(
                "INSERT INTO users (name, email, role, status, password_hash) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    role.title(),
                    email,
                    role,
                    status,
                    server.hash_password(password),
                ),
            )
            connection.commit()
        return cursor.lastrowid, email, password

    def login_as(self, email, password):
        status, session = self.request(
            "/api/auth/login",
            method="POST",
            body={"email": email, "password": password},
            csrf=False,
        )
        if status == 200:
            self.csrf_token = session["csrfToken"]
        return status, session

    def test_setup_authenticates_admin_and_protects_user_list(self):
        status, session = self.request("/api/auth/session")
        self.assertEqual(status, 200)
        self.assertTrue(session["setupRequired"])

        status, _ = self.request("/api/users")
        self.assertEqual(status, 401)

        session = self.setup_admin()
        self.assertTrue(session["authenticated"])
        self.assertEqual(session["user"]["role"], "admin")
        status, users = self.request("/api/users")
        self.assertEqual(status, 200)
        self.assertEqual(len(users), 4)
        self.assertNotIn("password_hash", users[0])

        with contextlib.closing(server.connect_database()) as connection:
            row = connection.execute(
                "SELECT password_hash FROM users WHERE email = ?",
                ("admin@madartech.local",),
            ).fetchone()
        self.assertTrue(row["password_hash"].startswith("pbkdf2_sha256$"))
        self.assertTrue(
            server.verify_password("Correct-Horse-Battery-1", row["password_hash"])
        )

        status, _ = self.request(
            "/api/auth/setup",
            method="POST",
            body={
                "name": "Other Admin",
                "email": "other@madartech.local",
                "password": "Another-Password-123",
            },
            csrf=False,
        )
        self.assertEqual(status, 409)

    def test_initial_setup_rejects_cross_origin_requests(self):
        status, _ = self.request(
            "/api/auth/setup",
            method="POST",
            body={
                "name": "Remote Admin",
                "email": "remote@madartech.local",
                "password": "Another-Password-123",
            },
            csrf=False,
            origin="https://attacker.example",
        )
        self.assertEqual(status, 403)
        status, session = self.request("/api/auth/session")
        self.assertEqual(status, 200)
        self.assertTrue(session["setupRequired"])

    def test_login_and_csrf_protected_user_crud(self):
        self.setup_admin()
        status, _ = self.request("/api/auth/logout", method="POST")
        self.assertEqual(status, 200)
        self.cookie = ""
        self.csrf_token = ""

        status, _ = self.request(
            "/api/auth/login",
            method="POST",
            body={"email": "admin@madartech.local", "password": "wrong-password"},
            csrf=False,
        )
        self.assertEqual(status, 401)

        status, session = self.request(
            "/api/auth/login",
            method="POST",
            body={
                "email": "admin@madartech.local",
                "password": "Correct-Horse-Battery-1",
            },
            csrf=False,
        )
        self.assertEqual(status, 200)
        self.csrf_token = session["csrfToken"]

        user = {
            "name": "New Member",
            "email": "new.member@example.test",
            "role": "member",
            "status": "active",
            "password": "New-Member-Password-1",
        }
        status, _ = self.request(
            "/api/users", method="POST", body=user, csrf=False
        )
        self.assertEqual(status, 403)
        status, _ = self.request(
            "/api/users",
            method="POST",
            body=user,
            origin="https://attacker.example",
        )
        self.assertEqual(status, 403)

        status, created = self.request("/api/users", method="POST", body=user)
        self.assertEqual(status, 201)
        user_id = created["id"]

        updated = dict(user, name="Updated Member", password="")
        status, changed = self.request(
            "/api/users/{}".format(user_id), method="PUT", body=updated
        )
        self.assertEqual(status, 200)
        self.assertEqual(changed["name"], "Updated Member")

        updated["password"] = "Replacement-Password-1"
        status, _ = self.request(
            "/api/users/{}".format(user_id), method="PUT", body=updated
        )
        self.assertEqual(status, 200)
        with contextlib.closing(server.connect_database()) as connection:
            row = connection.execute(
                "SELECT password_hash FROM users WHERE id = ?", (user_id,)
            ).fetchone()
        self.assertTrue(
            server.verify_password("Replacement-Password-1", row["password_hash"])
        )

        status, result = self.request(
            "/api/users/{}".format(user_id), method="DELETE"
        )
        self.assertEqual(status, 200)
        self.assertTrue(result["deleted"])

    def test_password_change_invalidates_admin_sessions(self):
        session = self.setup_admin()
        admin_id = session["user"]["id"]
        admin = {
            "name": "Local Admin",
            "email": "admin@madartech.local",
            "role": "admin",
            "status": "active",
            "password": "Replacement-Admin-Password-2",
            "current_password": "incorrect-current-password",
        }
        status, _ = self.request(
            "/api/users/{}".format(admin_id), method="PUT", body=admin
        )
        self.assertEqual(status, 403)

        admin["current_password"] = "Correct-Horse-Battery-1"
        status, _ = self.request(
            "/api/users/{}".format(admin_id), method="PUT", body=admin
        )
        self.assertEqual(status, 200)
        status, _ = self.request("/api/users")
        self.assertEqual(status, 401)

        self.cookie = ""
        self.csrf_token = ""
        for password, expected in (
            ("Correct-Horse-Battery-1", 401),
            ("Replacement-Admin-Password-2", 200),
        ):
            status, response = self.request(
                "/api/auth/login",
                method="POST",
                body={"email": "admin@madartech.local", "password": password},
                csrf=False,
            )
            self.assertEqual(status, expected)
            if status == 200:
                self.csrf_token = response["csrfToken"]

    def test_last_admin_cannot_be_removed_or_demoted(self):
        session = self.setup_admin()
        admin_id = session["user"]["id"]
        admin = {
            "name": "Local Admin",
            "email": "admin@madartech.local",
            "role": "editor",
            "status": "active",
            "password": "",
        }
        status, _ = self.request(
            "/api/users/{}".format(admin_id), method="PUT", body=admin
        )
        self.assertEqual(status, 409)
        status, _ = self.request(
            "/api/users/{}".format(admin_id), method="DELETE"
        )
        self.assertEqual(status, 409)

    def test_admin_settings_and_inquiries_require_authentication(self):
        status, _ = self.request("/api/inquiries")
        self.assertEqual(status, 401)
        status, _ = self.request(
            "/api/settings/content",
            method="PUT",
            body={"heroTitle": "Unauthorized"},
            csrf=False,
        )
        self.assertEqual(status, 401)

        self.setup_admin()
        status, _ = self.request(
            "/api/settings/content",
            method="PUT",
            body={"heroTitle": "Missing CSRF"},
            csrf=False,
        )
        self.assertEqual(status, 403)
        status, _ = self.request(
            "/api/settings/content",
            method="PUT",
            body={"primaryColor": "#123456"},
        )
        self.assertEqual(status, 200)
        status, _ = self.request("/api/inquiries")
        self.assertEqual(status, 200)

    def test_active_users_of_all_roles_can_log_in_and_inactive_users_cannot(self):
        expected = {}
        for role in ("editor", "member"):
            expected[role] = self.create_account(role)

        self.create_account("editor", status="inactive")
        for role in ("editor", "member"):
            _, email, password = expected[role]
            status, session = self.login_as(email, password)
            self.assertEqual(status, 200)
            self.assertEqual(session["user"]["role"], role)
            status, current = self.request("/api/auth/session")
            self.assertEqual(status, 200)
            self.assertEqual(current["user"]["role"], role)
            status, _ = self.request("/api/auth/logout", method="POST")
            self.assertEqual(status, 200)
            self.cookie = ""
            self.csrf_token = ""

        _, inactive_email, inactive_password = self.create_account(
            "member", status="inactive"
        )
        status, _ = self.login_as(inactive_email, inactive_password)
        self.assertEqual(status, 401)

    def test_editor_permissions_allow_content_but_deny_users_inquiries_and_theme(self):
        user_id, email, password = self.create_account("editor")
        status, session = self.login_as(email, password)
        self.assertEqual(status, 200)
        self.assertEqual(session["user"]["id"], user_id)

        status, profile = self.request("/api/users/me")
        self.assertEqual(status, 200)
        self.assertEqual(profile["role"], "editor")
        self.assertNotIn("password_hash", profile)

        for method, path, body in (
            ("GET", "/api/users", None),
            ("POST", "/api/users", {}),
            ("PUT", "/api/users/1", {}),
            ("DELETE", "/api/users/1", None),
            ("GET", "/api/inquiries", None),
        ):
            status, _ = self.request(path, method=method, body=body)
            self.assertEqual(status, 403, "{} {}".format(method, path))

        for kind in ("content", "sections", "media"):
            status, _ = self.request(
                "/api/settings/{}".format(kind),
                method="PUT",
                body={"heroTitle": "Updated by editor"},
            )
            self.assertEqual(status, 200, kind)

        status, _ = self.request(
            "/api/settings/content",
            method="PUT",
            body={"primaryColor": "#ffffff"},
        )
        self.assertEqual(status, 403)

    def test_member_is_read_only_except_for_own_profile(self):
        user_id, email, password = self.create_account("member")
        status, session = self.login_as(email, password)
        self.assertEqual(status, 200)
        profile_path = "/api/users/me"
        status, profile = self.request(profile_path)
        self.assertEqual(status, 200)
        self.assertEqual(profile["id"], user_id)

        for kind in ("content", "sections", "media"):
            status, _ = self.request(
                "/api/settings/{}".format(kind),
                method="PUT",
                body={"heroTitle": "Member write"},
            )
            self.assertEqual(status, 403, kind)
        status, _ = self.request("/api/users", method="GET")
        self.assertEqual(status, 403)

        status, changed = self.request(
            profile_path,
            method="PUT",
            body={"name": "Updated Member", "email": email},
        )
        self.assertEqual(status, 200)
        self.assertEqual(changed["user"]["name"], "Updated Member")
        status, _ = self.request(
            profile_path,
            method="PUT",
            body={
                "name": "Updated Member",
                "email": email,
                "role": "admin",
                "status": "active",
            },
        )
        self.assertEqual(status, 400)

        status, _ = self.request(
            profile_path,
            method="PUT",
            body={
                "name": "Updated Member",
                "email": email,
                "current_password": password,
                "password": "Replacement-Account-123",
            },
        )
        self.assertEqual(status, 200)
        status, _ = self.request("/api/users/me")
        self.assertEqual(status, 401)

    def test_role_change_revokes_existing_sessions_when_promoting_to_admin(self):
        self.setup_admin()
        admin_cookie = self.cookie
        admin_csrf = self.csrf_token
        editor_id, editor_email, editor_password = self.create_account("editor")
        status, _ = self.login_as(editor_email, editor_password)
        self.assertEqual(status, 200)
        editor_cookie = self.cookie
        editor_csrf = self.csrf_token

        self.cookie = admin_cookie
        self.csrf_token = admin_csrf
        status, _ = self.request(
            "/api/users/{}".format(editor_id),
            method="PUT",
            body={
                "name": "Editor",
                "email": editor_email,
                "role": "admin",
                "status": "active",
                "password": "",
            },
        )
        self.assertEqual(status, 200)

        self.cookie = editor_cookie
        self.csrf_token = editor_csrf
        status, session = self.request("/api/auth/session")
        self.assertEqual(status, 200)
        self.assertFalse(session["authenticated"])

    def test_missing_dashboard_html_returns_branded_404_error_page(self):
        request = urllib.request.Request(
            self.origin + "/dashboard/missing-page.html"
        )
        try:
            response = urllib.request.urlopen(request)
        except urllib.error.HTTPError as error:
            response = error
        self.assertEqual(response.status, 404)
        self.assertIn(
            "dashboard-error-scenarios",
            response.read().decode("utf-8"),
        )

    def test_initialize_migrates_existing_users_table(self):
        server.DATABASE_PATH = Path(self.temp_dir.name) / "legacy.db"
        with contextlib.closing(server.connect_database()) as connection:
            connection.execute(
                "CREATE TABLE users (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "name TEXT NOT NULL, email TEXT NOT NULL UNIQUE, "
                "role TEXT NOT NULL DEFAULT 'member', "
                "status TEXT NOT NULL DEFAULT 'active', "
                "created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
            )
        server.initialize_database()
        with contextlib.closing(server.connect_database()) as connection:
            columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(users)")
            }
            self.assertIn("password_hash", columns)
            self.assertEqual(
                connection.execute("SELECT COUNT(*) FROM users").fetchone()[0], 4
            )


if __name__ == "__main__":
    unittest.main()
