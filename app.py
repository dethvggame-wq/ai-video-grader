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
import itertools
import shutil
import subprocess
import tempfile
import threading

import fonts
import videoserver

WINDOW = None  # ទុកនៅខាងក្រៅ Api (pywebview មិនត្រូវការមើល object នេះ)
VIDEO = {}
PRESETS = {}
EXPORT = {}
PROXY = {}
LOCK = threading.Lock()
COUNTER = itertools.count()
VIDEO_TYPES = ("Video files (*.mp4;*.mov;*.mkv;*.avi;*.webm;*.m4v)",)


def _b64(path):
    with open(path, "rb") as f:
        return "data:image/jpeg;base64," + base64.b64encode(f.read()).decode()


def _dialog(kind):
    fd = getattr(webview, "FileDialog", None)
    if fd is not None:
        return getattr(fd, kind)
    return {"OPEN": webview.OPEN_DIALOG, "SAVE": webview.SAVE_DIALOG}[kind]


def _reload():
    PRESETS.clear()
    for p in grader.load_presets():
        PRESETS[p["id"]] = p
    return [{k: p[k] for k in ("id", "name", "icon", "colors", "user")} for p in PRESETS.values()]


def _chain(preset_id, intensity, auto, adj=None):
    """filter ពណ៌ — None បើគ្មាន preset, auto ឬ adjust"""
    auto_f = VIDEO.get("auto", "") if auto else ""
    p = PRESETS.get(preset_id) if preset_id else None
    return grader.full_chain(p["filter"] if p else None, intensity, auto_f, adj)


def _b64file(path):
    if not path:
        return None
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode()


def _settings():
    try:
        with open(os.path.join(HERE, "settings.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _thumbs():
    out = {}
    if not VIDEO:
        return out
    for pid, p in PRESETS.items():
        dst = os.path.join(grader.WORK, f"t_{next(COUNTER)}.jpg")
        try:
            out[pid] = _b64(grader.apply_to_image(VIDEO["thumb"], grader.build_chain(p["filter"]), dst))
        except Exception as e:  # noqa: BLE001
            print(f"thumb failed {pid}: {e}")
    return out


class Api:
    def get_state(self):
        return {"version": updater.local_version(), "presets": _reload(),
                "templates": grader.load_text_templates(), "fonts": fonts.catalog()}

    def pick_video(self):
        res = WINDOW.create_file_dialog(_dialog("OPEN"), file_types=VIDEO_TYPES)
        if not res:
            return None
        path = res[0] if isinstance(res, (list, tuple)) else res
        frames = grader.extract_frames(path)
        info = grader.video_info(path)
        VIDEO.clear()
        VIDEO.update(path=path, frame=frames[1], thumb=grader.make_thumb(frames[1]),
                     auto=grader.auto_filter(grader.analyze(frames)), info=info)
        dur = info["duration"]
        size = os.path.getsize(path) / 1024 / 1024
        return {"name": os.path.basename(path),
                "meta": f"{int(dur // 60)}:{int(dur % 60):02d} នាទី · {info['w']}×{info['h']} · {size:.1f} MB",
                "info": info, "original": _b64(frames[1]), "thumbs": _thumbs(),
                "bytes": os.path.getsize(path)}

    def render(self, preset_id, intensity, auto, adj=None):
        if not VIDEO:
            raise ValueError("សូមជ្រើស video ជាមុនសិន")
        with LOCK:
            chain = _chain(preset_id, intensity, auto, adj) or "null"
            dst = os.path.join(grader.WORK, f"r_{next(COUNTER)}.jpg")
            return _b64(grader.apply_to_image(VIDEO["frame"], chain, dst))

    def frame_at(self, t, preset_id, intensity, auto, adj=None):
        """រូបពី video នៅវិនាទី t (មានកែពណ៌បើបានជ្រើស)"""
        if not VIDEO:
            raise ValueError("សូមជ្រើស video ជាមុនសិន")
        with LOCK:
            raw = grader.frame_at(VIDEO["path"], float(t))
            chain = _chain(preset_id, intensity, auto, adj)
            if not chain:
                return _b64(raw)
            dst = os.path.join(grader.WORK, f"ft_{next(COUNTER)}.jpg")
            return _b64(grader.apply_to_image(raw, chain, dst))

    def color_lut(self, preset_id, intensity, auto, adj=None):
        """LUT សម្រាប់កែពណ៌ពេលចាក់ video (preview លើ GPU)"""
        if not VIDEO:
            return None
        chain = _chain(preset_id, intensity, auto, adj)
        if not chain:
            return None
        path, vig = grader.make_lut(chain)
        return {"lut": "data:image/png;base64," + _b64file(path), "n": 64, "vignette": vig}

    def start_proxy(self):
        """បង្កើត video preview នៅ background — JS សួរ proxy_status() ដើម្បីដឹងភាគរយ"""
        if not VIDEO:
            return False
        path = VIDEO["path"]
        PROXY.clear()
        PROXY.update(path=path, pct=0.0, url=None, bytes=0, error=None)

        def run():
            try:
                out = grader.make_proxy(path, progress=lambda f: PROXY.update(pct=f) if PROXY.get("path") == path else None)
                if PROXY.get("path") == path:
                    PROXY.update(url=videoserver.serve(out), bytes=os.path.getsize(out), pct=1.0)
            except Exception as e:  # noqa: BLE001
                print(f"proxy failed: {e}")
                if PROXY.get("path") == path:
                    PROXY.update(error=str(e))
        threading.Thread(target=run, daemon=True).start()
        return True

    def proxy_status(self):
        return {k: PROXY.get(k) for k in ("pct", "url", "bytes", "error")}

    def original_url(self):
        return videoserver.serve(VIDEO["path"]) if VIDEO else None

    def log(self, msg):
        """កំណត់ត្រាពី UI ទៅ app.log (សម្រាប់ស្វែងរកបញ្ហា)"""
        print(f"[ui {time.strftime('%H:%M:%S')}] {msg}")
        return True

    def get_font(self, family):
        files = fonts.get(family)
        if not files["400"]:
            raise ValueError(f"មិនអាចទាញយក font '{family}' បានទេ — ពិនិត្យ internet (ត្រូវការតែលើកដំបូង)")
        return {"400": _b64file(files["400"]), "700": _b64file(files["700"])}

    def reload_presets(self):
        presets = _reload()
        return {"presets": presets, "thumbs": _thumbs(), "templates": grader.load_text_templates()}

    def open_user_presets(self):
        os.makedirs(grader.USER_DIR, exist_ok=True)
        if os.name == "nt":
            os.startfile(grader.USER_DIR)  # noqa: S606
        return grader.USER_DIR

    # ---------- Export (ពណ៌ + អក្សរ) ----------
    def pick_image(self):
        """ជ្រើស Logo / រូបភាព សម្រាប់ដាក់លើ video"""
        res = WINDOW.create_file_dialog(_dialog("OPEN"), file_types=(
            "Images (*.png;*.jpg;*.jpeg;*.webp;*.gif;*.bmp)",))
        if not res:
            return None
        path = res[0] if isinstance(res, (list, tuple)) else res
        png = grader.prepare_image(path)
        return {"name": os.path.basename(path), "src": "data:image/png;base64," + _b64file(png)}

    def get_setting(self, key, default=None):
        return _settings().get(key, default)

    def set_setting(self, key, value):
        data = _settings()
        data[key] = value
        with open(os.path.join(HERE, "settings.json"), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        return True

    def export_begin(self, preset_id, intensity, auto, t0, t1, adj=None, blurs=None, clips=None):
        if not VIDEO:
            raise ValueError("សូមជ្រើស video ជាមុនសិន")
        base = os.path.splitext(os.path.basename(VIDEO["path"]))[0]
        res = WINDOW.create_file_dialog(_dialog("SAVE"), save_filename=f"{base}_edited.mp4",
                                        file_types=("MP4 video (*.mp4)",))
        if not res:
            return None
        out = res[0] if isinstance(res, (list, tuple)) else res
        if not out.lower().endswith(".mp4"):
            out += ".mp4"
        info = dict(VIDEO["info"])
        clips = [{"in": float(c["in"]), "out": float(c["out"])} for c in (clips or []) if float(c["out"]) - float(c["in"]) > 0.02]
        if clips:            # ✂️ ប្រវែង video ក្រោយកាត់
            info["duration"] = sum(c["out"] - c["in"] for c in clips)
        t0 = max(0.0, float(t0 or 0))
        t1 = min(info["duration"], float(t1 or 0))
        n = max(0, int(round((t1 - t0) * info["fps"])))
        folder = tempfile.mkdtemp(dir=grader.WORK, prefix="text_")
        jobs = []
        for bi, b in enumerate(blurs or []):     # blur/mosaic layer នីមួយៗ មាន mask ផ្ទាល់ខ្លួន
            s0 = max(0.0, float(b["start"])); s1 = min(info["duration"], float(b["end"]))
            if s1 - s0 < 0.05:
                continue
            jobs.append({"i": bi, "dir": tempfile.mkdtemp(dir=grader.WORK, prefix="mask_"), "start": s0, "end": s1,
                         "mode": b.get("mode"), "strength": b.get("strength", 50),
                         "frames": int(round((s1 - s0) * info["fps"])) + 2})
        EXPORT.clear()
        EXPORT.update(out=out, dir=folder, jobs=jobs, t0=t0, chain=_chain(preset_id, intensity, auto, adj), clips=clips or None)
        # mask តូចជាង video (លឿន) — ពង្រីកវិញក្នុង FFmpeg
        mw = min(480, info["w"]); mh = max(2, round(mw * info["h"] / info["w"] / 2) * 2)
        return {"w": info["w"], "h": info["h"], "fps": info["fps"], "t0": t0, "frames": n, "mw": mw, "mh": mh,
                "masks": [{"i": j["i"], "start": j["start"], "frames": j["frames"]} for j in jobs]}

    def export_mask_frames(self, job, start, frames):
        for i, data in enumerate(frames):
            raw = base64.b64decode(data.split(",", 1)[1])
            with open(os.path.join(EXPORT["jobs"][job]["dir"], f"m_{start + i:05d}.png"), "wb") as f:
                f.write(raw)
        return True

    def export_frames(self, start, frames):
        for i, data in enumerate(frames):
            raw = base64.b64decode(data.split(",", 1)[1])
            with open(os.path.join(EXPORT["dir"], f"f_{start + i:05d}.png"), "wb") as f:
                f.write(raw)
        return True

    def export_finish(self):
        info = VIDEO["info"]
        try:
            grader.export_full(VIDEO["path"], EXPORT["chain"], EXPORT["dir"], info["fps"],
                               EXPORT["t0"], EXPORT["out"], EXPORT.get("jobs"), (info["w"], info["h"]), EXPORT.get("clips"))
        finally:
            shutil.rmtree(EXPORT["dir"], ignore_errors=True)
            for j in EXPORT.get("jobs") or []:
                shutil.rmtree(j["dir"], ignore_errors=True)
        out = EXPORT["out"]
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
    with open(os.path.join(HERE, "textfx.js"), encoding="utf-8") as f:
        html = html.replace("<!--TEXTFX-->", "<script>" + f.read() + "</script>")
    with open(os.path.join(HERE, "i18n.js"), encoding="utf-8") as f:
        html = html.replace("<!--I18N-->", "<script>" + f.read() + "</script>")
    fonts.prefetch_all()  # ទាញ font នៅ background សម្រាប់ប្រើ offline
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
