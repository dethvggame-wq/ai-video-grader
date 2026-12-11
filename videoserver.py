"""
Server តូចមួយលើកុំព្យូទ័រផ្ទាល់ (127.0.0.1) សម្រាប់ចាក់ video ក្នុង app
- គាំទ្រ Range (ទាញ timeline បាន)
- HTTP/1.1 keep-alive + TCP_NODELAY → មិនរង់ចាំ ~200ms រាល់សំណើលើ Windows (ធ្វើឲ្យ video ទាក់)
"""
import http.server
import mimetypes
import os
import socket
import socketserver
import threading
import urllib.parse

STATE = {"path": None}
FILES = {}          # token → path (video ច្រើន)
TYPES = {".mp4": "video/mp4", ".m4v": "video/mp4", ".mov": "video/mp4", ".webm": "video/webm", ".mkv": "video/x-matroska"}
MAX_CHUNK = 16 * 1024 * 1024      # ផ្ញើម្តងមិនលើស 16MB (client សុំបន្តដោយ keep-alive)


class _Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def setup(self):
        super().setup()
        try:
            self.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except OSError:
            pass

    def log_message(self, *a):
        pass

    def _send(self, head_only):
        route = urllib.parse.urlparse(self.path).path
        path = FILES.get(route[len("/v/"):]) if route.startswith("/v/") else (STATE["path"] if route.startswith("/video") else None)
        if not path or not os.path.exists(path):
            self.send_error(404)
            return
        size = os.path.getsize(path)
        start, end = 0, size - 1
        rng = self.headers.get("Range")
        partial = False
        if rng and rng.startswith("bytes="):
            a, _, b = rng[6:].split(",")[0].partition("-")
            try:
                if a:
                    start = int(a)
                    end = int(b) if b else size - 1
                elif b:
                    start = max(0, size - int(b))
                partial = True
            except ValueError:
                start, end = 0, size - 1
        if start >= size:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{size}")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        end = min(end, size - 1)
        if partial:
            end = min(end, start + MAX_CHUNK - 1)
        length = end - start + 1
        ext = os.path.splitext(path)[1].lower()
        self.send_response(206 if partial else 200)
        if partial:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Type", TYPES.get(ext) or mimetypes.guess_type(path)[0] or "application/octet-stream")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Expose-Headers", "Content-Length, Content-Range")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        if head_only:
            return
        try:
            with open(path, "rb") as f:
                f.seek(start)
                left = length
                while left > 0:
                    chunk = f.read(min(1 << 20, left))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    left -= len(chunk)
        except (ConnectionResetError, BrokenPipeError, ConnectionAbortedError, OSError):
            self.close_connection = True

    def do_GET(self):  # noqa: N802
        self._send(False)

    def do_HEAD(self):  # noqa: N802
        self._send(True)


class _Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request, client_address):  # browser បិទ connection → មិនមែនជា error ទេ
        pass


_srv = None


def start():
    global _srv
    if _srv is None:
        _srv = _Server(("127.0.0.1", 0), _Handler)
        threading.Thread(target=_srv.serve_forever, daemon=True).start()
    return _srv.server_address[1]


def serve(path):
    token = f"{abs(hash(os.path.abspath(path))) % 10**12}"
    FILES[token] = path
    STATE["path"] = path
    return f"http://127.0.0.1:{start()}/v/{token}"
