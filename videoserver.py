"""
Server តូចមួយលើកុំព្យូទ័រផ្ទាល់ (127.0.0.1) សម្រាប់ចាក់ video ក្នុង app — គាំទ្រ Range (ទាញ timeline បាន)
"""
import http.server
import mimetypes
import os
import socketserver
import threading
import urllib.parse

STATE = {"path": None}
TYPES = {".mp4": "video/mp4", ".m4v": "video/mp4", ".mov": "video/mp4", ".webm": "video/webm", ".mkv": "video/x-matroska"}


class _Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):  # noqa: N802
        path = STATE["path"]
        if not urllib.parse.urlparse(self.path).path.startswith("/video") or not path or not os.path.exists(path):
            self.send_error(404)
            return
        size = os.path.getsize(path)
        start, end = 0, size - 1
        rng = self.headers.get("Range")
        if rng and rng.startswith("bytes="):
            a, _, b = rng[6:].partition("-")
            if a:
                start = int(a)
                end = int(b) if b else end
            elif b:
                start = max(0, size - int(b))
            end = min(end, size - 1)
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        else:
            self.send_response(200)
        ext = os.path.splitext(path)[1].lower()
        self.send_header("Content-Type", TYPES.get(ext) or mimetypes.guess_type(path)[0] or "application/octet-stream")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        try:
            with open(path, "rb") as f:
                f.seek(start)
                left = end - start + 1
                while left > 0:
                    chunk = f.read(min(1 << 20, left))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    left -= len(chunk)
        except (ConnectionResetError, BrokenPipeError, ConnectionAbortedError):
            pass


class _Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


_srv = None


def start():
    global _srv
    if _srv is None:
        _srv = _Server(("127.0.0.1", 0), _Handler)
        threading.Thread(target=_srv.serve_forever, daemon=True).start()
    return _srv.server_address[1]


def serve(path):
    STATE["path"] = path
    return f"http://127.0.0.1:{start()}/video?{abs(hash(path)) % 10**9}"
