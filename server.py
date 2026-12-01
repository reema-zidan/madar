import json
import mimetypes
import os
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parent
DATABASE_PATH = ROOT / "db" / "madar-tech.db"
SCHEMA_PATH = ROOT / "db" / "01_create_database.sql"
MAX_JSON_SIZE = 2 * 1024 * 1024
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
            if len(parts) == 3 and parts[:2] == ["api", "settings"]:
                kind = parts[2]
                if kind not in SETTING_COLUMNS:
                    self._send_json({"error": "Unknown setting type"}, 404, method)
                elif method == "GET":
                    self._get_settings(kind)
                elif method == "PUT":
                    self._put_settings(kind)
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

    def _put_settings(self, kind):
        body = self._read_json()
        if not isinstance(body, dict):
            self._send_json({"error": "Settings must be a JSON object"}, 400)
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
        with connect_database() as connection:
            rows = connection.execute(
                "SELECT id, name, email, phone, message, status, created_at "
                "FROM inquiries ORDER BY created_at DESC"
            ).fetchall()
        self._send_json([dict(row) for row in rows])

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

    def _send_json(self, value, status=200, method=None):
        body = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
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
