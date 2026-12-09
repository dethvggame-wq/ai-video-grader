"""
AI Video Grader — កែ color tone របស់ video ដោយគ្រាន់តែចុចជ្រើស
ដំណើរការ៖  python app.py
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)

# ពេលបើកដោយគ្មានផ្ទាំង cmd (pythonw) សរសេរ log ទៅ app.log វិញ
if sys.stdout is None or sys.stderr is None:
    _log = open(os.path.join(HERE, "app.log"), "w", encoding="utf-8", buffering=1)
    sys.stdout = sys.stderr = _log


def show_error(msg):
    print(msg)
    if os.name == "nt":
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, msg, "AI Video Grader", 0x10)


def _excepthook(t, e, tb):
    import traceback
    traceback.print_exception(t, e, tb)
    show_error(f"មាន error៖\n\n{e}\n\nសូមផ្ញើ file app.log ទៅ Claude")


sys.excepthook = _excepthook

import updater

# ពិនិត្យ update មុនពេលបើក app
_updated, _new_ver = updater.check_and_update()
if _updated:
    updater.restart()

try:
    import webview
    import grader
except Exception as e:  # noqa: BLE001
    show_error(f"មិនអាចបើក app បានទេ — សូមដំណើរការ install.bat ម្តងទៀត\n\n{e}")
    sys.exit(1)

import base64
import json
import subprocess

SETTINGS = os.path.join(HERE, "settings.json")
WINDOW = None  # ទុកនៅខាងក្រៅ Api (pywebview មិនត្រូវការមើល object នេះ)
VIDEO = {}

PRESET_STYLE = {
    "Cinematic": ("🎬", ["#1e3a5f", "#c2885a"]),
    "Teal & Orange": ("🌅", ["#0f766e", "#f97316"]),
    "Vintage Film": ("📼", ["#7c5a3a", "#e3c08d"]),
    "Bright & Clean": ("☀️", ["#7dd3fc", "#fef9c3"]),
    "Moody Dark": ("🌙", ["#0f172a", "#334155"]),
    "Warm Golden Hour": ("🌇", ["#b45309", "#fcd34d"]),
    "Black & White": ("🖤", ["#111111", "#d4d4d4"]),
}
VIDEO_TYPES = ("Video files (*.mp4;*.mov;*.mkv;*.avi;*.webm;*.m4v)",)


def _load_key():
    try:
        with open(SETTINGS, encoding="utf-8") as f:
            return json.load(f).get("api_key", "")
    except (OSError, ValueError):
        return os.environ.get("ANTHROPIC_API_KEY", "")


def _b64(path):
    with open(path, "rb") as f:
        return "data:image/jpeg;base64," + base64.b64encode(f.read()).decode()


def _dialog(kind):
    fd = getattr(webview, "FileDialog", None)
    if fd is not None:
        return getattr(fd, kind)
    return {"OPEN": webview.OPEN_DIALOG, "SAVE": webview.SAVE_DIALOG}[kind]


class Api:
    def get_state(self):
        key = _load_key()
        return {
            "version": updater.local_version(),
            "has_key": bool(key),
            "key": key,
            "presets": [{"name": n, "icon": PRESET_STYLE.get(n, ("🎨", []))[0],
                         "colors": PRESET_STYLE.get(n, ("", ["#334155", "#64748b"]))[1]}
                        for n in grader.PRESETS],
        }

    def save_key(self, key):
        with open(SETTINGS, "w", encoding="utf-8") as f:
            json.dump({"api_key": key.strip()}, f)
        return True

    def pick_video(self):
        res = WINDOW.create_file_dialog(_dialog("OPEN"), file_types=VIDEO_TYPES)
        if not res:
            return None
        path = res[0] if isinstance(res, (list, tuple)) else res
        frames = grader.extract_frames(path)
        dur = grader.get_duration(path)
        VIDEO.clear()
        VIDEO.update(path=path, frames=frames)
        size = os.path.getsize(path) / 1024 / 1024
        return {"name": os.path.basename(path),
                "meta": f"{int(dur // 60)}:{int(dur % 60):02d} នាទី · {size:.1f} MB",
                "thumb": _b64(frames[1])}

    def grade(self, preset, intensity, note):
        if not VIDEO:
            raise ValueError("សូមជ្រើស video ជាមុនសិន")
        key = _load_key()
        if not key:
            raise ValueError("សូមដាក់ Claude API key ក្នុង ⚙️ ការកំណត់")
        try:
            chain, explanation = grader.ask_claude(VIDEO["frames"], preset, int(intensity),
                                                   note or "", key)
        except Exception as e:  # noqa: BLE001
            msg = str(e)
            if "authentication" in msg.lower() or "401" in msg:
                raise ValueError("API key មិនត្រឹមត្រូវ — សូមពិនិត្យក្នុង ⚙️ ការកំណត់") from e
            if "credit" in msg.lower() or "billing" in msg.lower():
                raise ValueError("គណនី Claude API អស់លុយ — សូមបញ្ចូលលុយនៅ console.anthropic.com") from e
            raise
        after = grader.apply_to_image(VIDEO["frames"][1], chain)
        return {"before": _b64(VIDEO["frames"][1]), "after": _b64(after),
                "explanation": explanation, "chain": chain}

    def export_video(self, chain):
        if not VIDEO:
            raise ValueError("សូមជ្រើស video ជាមុនសិន")
        chain = grader.validate_filter(chain or "")
        base = os.path.splitext(os.path.basename(VIDEO["path"]))[0]
        res = WINDOW.create_file_dialog(_dialog("SAVE"), save_filename=f"{base}_graded.mp4",
                                        file_types=("MP4 video (*.mp4)",))
        if not res:
            return None
        out = res[0] if isinstance(res, (list, tuple)) else res
        if not out.lower().endswith(".mp4"):
            out += ".mp4"
        grader.apply_to_video(VIDEO["path"], chain, out)
        if os.name == "nt":
            subprocess.Popen(["explorer", "/select,", os.path.normpath(out)])
        return out


def main():
    global WINDOW
    if not grader.check_ffmpeg():
        show_error("រកមិនឃើញ FFmpeg ទេ — សូមដំណើរការ install.bat ម្តងទៀត")
        return
    with open(os.path.join(HERE, "ui.html"), encoding="utf-8") as f:
        html = f.read()
    WINDOW = webview.create_window("AI Video Grader", html=html, js_api=Api(),
                                   width=1360, height=860, min_size=(1000, 660),
                                   background_color="#0a0d14")
    webview.start()
    os._exit(0)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001
        show_error(f"មាន error៖\n\n{e}\n\nសូមផ្ញើ file app.log ទៅ Claude")
        raise
