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
PROXY_LOCK = threading.Lock()
SOURCES = {}        # sid → {path, info, name, bytes, proxy}
_SID = itertools.count(1)
LOCK = threading.Lock()
COUNTER = itertools.count()
VIDEO_TYPES = ("Video files (*.mp4;*.mov;*.mkv;*.avi;*.webm;*.m4v)",)
PROJECT_TYPES = ("AI Video Grader project (*.avgp)",)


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


def _auto_for(sid):
    """⚡ ពណ៌ស្វ័យប្រវត្តិ គិតតាម video នីមួយៗ (គណនាម្តង ហើយចងចាំ)"""
    src = SOURCES.get(sid)
    if not src:
        return VIDEO.get("auto", "")
    if "auto" not in src:
        try:
            src["auto"] = grader.auto_filter(grader.analyze(grader.extract_frames(src["path"])))
        except Exception as e:  # noqa: BLE001
            print(f"auto analyze failed {src['name']}: {e}")
            src["auto"] = VIDEO.get("auto", "")
    return src["auto"]


def _chain(preset_id, intensity, auto, adj=None, sid=None):
    """filter ពណ៌ — None បើគ្មាន preset, auto ឬ adjust"""
    auto_f = _auto_for(sid) if auto else ""
    p = PRESETS.get(preset_id) if preset_id else None
    return grader.full_chain(p["filter"] if p else None, intensity, auto_f, adj)


def _b64file(path):
    if not path:
        return None
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode()


def _register(path):
    """ចុះឈ្មោះ video មួយ (ប្រើក្នុង project) — ត្រឡប់ព័ត៌មានសម្រាប់ UI"""
    for sid, src in SOURCES.items():
        if src["path"] == path:
            return sid, src
    info = grader.video_info(path)
    sid = f"S{next(_SID)}"
    SOURCES[sid] = {"path": path, "info": info, "name": os.path.basename(path), "bytes": os.path.getsize(path),
                    "proxy": {"pct": 0.0, "url": None, "bytes": 0, "error": None, "started": False}}
    return sid, SOURCES[sid]


def _src_payload(sid, src, thumb=True):
    info = src["info"]
    d = {"sid": sid, "name": src["name"], "info": info, "bytes": src["bytes"]}
    if thumb:
        try:
            d["thumb"] = _b64(grader.make_thumb(grader.frame_at(src["path"], info["duration"] / 2, width=320)))
        except Exception:  # noqa: BLE001
            d["thumb"] = None
    return d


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
        res = WINDOW.create_file_dialog(_dialog("OPEN"), file_types=VIDEO_TYPES, allow_multiple=True)
        if not res:
            return None
        return self._open_paths(list(res) if isinstance(res, (list, tuple)) else [res])

    # ---------------- 💾 Project (រក្សាទុក / បើកវិញ) ----------------
    def save_project(self, data, path=None):
        """រក្សា project (.avgp = JSON)៖ video ដែលប្រើ, ដុំ video, អក្សរ, shape, ពណ៌…"""
        if not path:
            base = os.path.splitext(os.path.basename(VIDEO.get("path") or "project"))[0]
            res = WINDOW.create_file_dialog(_dialog("SAVE"), save_filename=f"{base}.avgp", file_types=PROJECT_TYPES)
            if not res:
                return None
            path = res[0] if isinstance(res, (list, tuple)) else res
            if not path.lower().endswith(".avgp"):
                path += ".avgp"
        d = json.loads(data)
        d["sources"] = [{"sid": sid, "path": src["path"], "name": src["name"]} for sid, src in SOURCES.items()]
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        os.replace(tmp, path)
        return {"path": path, "name": os.path.basename(path)}

    def autosave(self, data):
        if not SOURCES:
            return False
        self.save_project(data, os.path.join(HERE, "autosave.avgp"))
        return True

    def open_project(self, path=None):
        """អាន project → រក video ដែលបាត់ (ក្នុង folder project) → ត្រឡប់ទិន្នន័យ"""
        if not path:
            res = WINDOW.create_file_dialog(_dialog("OPEN"), file_types=PROJECT_TYPES)
            if not res:
                return None
            path = res[0] if isinstance(res, (list, tuple)) else res
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        folder = os.path.dirname(path)
        for s_ in d.get("sources", []):
            p_ = s_.get("path") or ""
            if not os.path.exists(p_):
                alt = os.path.join(folder, s_.get("name") or os.path.basename(p_))
                s_["path"] = alt if os.path.exists(alt) else None
        return {"project": d, "file": path, "name": os.path.basename(path),
                "missing": [s_["name"] for s_ in d.get("sources", []) if not s_["path"]]}

    def locate_video(self):
        res = WINDOW.create_file_dialog(_dialog("OPEN"), file_types=VIDEO_TYPES)
        if not res:
            return None
        return res[0] if isinstance(res, (list, tuple)) else res

    def load_sources(self, paths):
        """បើក video របស់ project (ទីមួយ = ទំហំ project)"""
        return self._open_paths(paths)

    def quit_app(self):
        """បិទ app ពិតប្រាកដ (បន្ទាប់ពីអ្នកប្រើយល់ព្រម)"""
        QUIT["ok"] = True
        threading.Thread(target=WINDOW.destroy, daemon=True).start()
        return True

    def has_autosave(self):
        p_ = os.path.join(HERE, "autosave.avgp")
        if not os.path.exists(p_):
            return None
        return {"time": os.path.getmtime(p_), "file": p_}

    def _open_paths(self, paths):
        path = paths[0]
        frames = grader.extract_frames(path)
        info = grader.video_info(path)
        VIDEO.clear()
        VIDEO.update(path=path, frame=frames[1], thumb=grader.make_thumb(frames[1]),
                     auto=grader.auto_filter(grader.analyze(frames)), info=info)
        SOURCES.clear()
        sid, src = _register(path)
        src["auto"] = VIDEO["auto"]
        more = []
        for extra in paths[1:]:                  # ជ្រើសច្រើន file ម្តង → video ទី២, ទី៣ … តភ្ជាប់បន្ត
            try:
                s2, x2 = _register(extra)
                more.append(_src_payload(s2, x2))
            except Exception as e:  # noqa: BLE001
                print(f"add video failed {extra}: {e}")
                more.append({"error": f"{os.path.basename(extra)}: មិនអាចបើក video នេះបានទេ"})
        dur = info["duration"]
        size = os.path.getsize(path) / 1024 / 1024
        return {"name": os.path.basename(path), "sid": sid,
                "meta": f"{int(dur // 60)}:{int(dur % 60):02d} នាទី · {info['w']}×{info['h']} · {size:.1f} MB",
                "info": info, "original": _b64(frames[1]), "thumbs": _thumbs(),
                "bytes": os.path.getsize(path), "source": _src_payload(sid, src), "more": more}

    def add_videos(self):
        """➕ បន្ថែម video ច្រើន (ជ្រើសបានច្រើន file ម្តង)"""
        if not VIDEO:
            return self.pick_video()
        res = WINDOW.create_file_dialog(_dialog("OPEN"), file_types=VIDEO_TYPES, allow_multiple=True)
        if not res:
            return None
        paths = list(res) if isinstance(res, (list, tuple)) else [res]
        out = []
        for path in paths:
            try:
                sid, src = _register(path)
                out.append(_src_payload(sid, src))
            except Exception as e:  # noqa: BLE001
                print(f"add video failed {path}: {e}")
                out.append({"error": f"{os.path.basename(path)}: មិនអាចបើក video នេះបានទេ"})
        return out

    def render(self, preset_id, intensity, auto, adj=None):
        if not VIDEO:
            raise ValueError("សូមជ្រើស video ជាមុនសិន")
        with LOCK:
            chain = _chain(preset_id, intensity, auto, adj) or "null"
            dst = os.path.join(grader.WORK, f"r_{next(COUNTER)}.jpg")
            return _b64(grader.apply_to_image(VIDEO["frame"], chain, dst))

    def frame_at(self, t, preset_id, intensity, auto, adj=None, sid=None):
        """រូបពី video នៅវិនាទី t (មានកែពណ៌បើបានជ្រើស)"""
        if not VIDEO:
            raise ValueError("សូមជ្រើស video ជាមុនសិន")
        with LOCK:
            path = SOURCES[sid]["path"] if sid in SOURCES else VIDEO["path"]
            raw = grader.frame_at(path, float(t))
            chain = _chain(preset_id, intensity, auto, adj, sid)
            if not chain:
                return _b64(raw)
            dst = os.path.join(grader.WORK, f"ft_{next(COUNTER)}.jpg")
            return _b64(grader.apply_to_image(raw, chain, dst))

    def color_lut(self, preset_id, intensity, auto, adj=None, sid=None):
        """LUT សម្រាប់កែពណ៌ពេលចាក់ video (preview លើ GPU)"""
        if not VIDEO:
            return None
        chain = _chain(preset_id, intensity, auto, adj, sid)
        if not chain:
            return None
        path, vig = grader.make_lut(chain)
        return {"lut": "data:image/png;base64," + _b64file(path), "n": 64, "vignette": vig}

    def start_proxy(self, sid=None):
        """បង្កើត video preview នៅ background — JS សួរ proxy_status(sid)"""
        sid = sid or next(iter(SOURCES), None)
        src = SOURCES.get(sid)
        if not src:
            return False
        px = src["proxy"]
        if px["started"]:
            return True
        px.update(started=True, pct=0.0, url=None, error=None)

        def run():
            with PROXY_LOCK:                   # ម្តងមួយ → មិនធ្វើឲ្យកុំព្យូទ័រយឺត
                try:
                    out = grader.make_proxy(src["path"], progress=lambda f: px.update(pct=f))
                    px.update(url=videoserver.serve(out), bytes=os.path.getsize(out), pct=1.0)
                except Exception as e:  # noqa: BLE001
                    print(f"proxy failed {src['name']}: {e}")
                    px.update(error=str(e))
        threading.Thread(target=run, daemon=True).start()
        return True

    def proxy_status(self, sid=None):
        sid = sid or next(iter(SOURCES), None)
        px = SOURCES.get(sid, {}).get("proxy", {})
        return {k: px.get(k) for k in ("pct", "url", "bytes", "error")}

    def original_url(self, sid=None):
        sid = sid or next(iter(SOURCES), None)
        return videoserver.serve(SOURCES[sid]["path"]) if sid in SOURCES else None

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

    def export_begin(self, preset_id, intensity, auto, t0, t1, adj=None, blurs=None, clips=None, opts=None):
        if not VIDEO:
            raise ValueError("សូមជ្រើស video ជាមុនសិន")
        opts = opts or {}
        base = os.path.splitext(os.path.basename(VIDEO["path"]))[0]
        tag = {"720": "_720p", "1080": "_1080p", "1440": "_2K", "2160": "_4K"}.get(str(opts.get("res")), "")
        res = WINDOW.create_file_dialog(_dialog("SAVE"), save_filename=f"{base}_edited{tag}.mp4",
                                        file_types=("MP4 video (*.mp4)",))
        if not res:
            return None
        out = res[0] if isinstance(res, (list, tuple)) else res
        if not out.lower().endswith(".mp4"):
            out += ".mp4"
        canvas = VIDEO["info"]
        clips = [{"sid": c.get("sid") or next(iter(SOURCES)), "in": float(c["in"]), "out": float(c["out"]),
                  "speed": float(c.get("speed", 1) or 1), "fx": c.get("fx"), "tr": c.get("tr"), "grade": c.get("grade")}
                 for c in (clips or []) if float(c["out"]) - float(c["in"]) > 0.02]
        for c in clips:                          # ពណ៌៖ ដុំដែលមានពណ៌ដាច់ដោយឡែក ឬពណ៌រួម (auto តាម video នីមួយៗ)
            g = c.pop("grade", None)
            c["chain"] = (_chain(g.get("preset"), g.get("intensity", 100), g.get("auto"), g.get("adj"), c["sid"]) if g
                          else _chain(preset_id, intensity, auto, adj, c["sid"]))
        if not clips:
            sid = next(iter(SOURCES))
            clips = [{"sid": sid, "in": 0.0, "out": SOURCES[sid]["info"]["duration"], "speed": 1.0}]
        W, H = grader.output_size(canvas["w"], canvas["h"], opts.get("res", "orig"))
        fps = float(opts.get("fps") or canvas["fps"] or 30)
        fps = max(1.0, min(60.0, fps))
        dur = grader.project_duration(clips)
        t0 = max(0.0, float(t0 or 0))
        t1 = min(dur, float(t1 or 0))
        n = max(0, int(round((t1 - t0) * fps)))
        folder = tempfile.mkdtemp(dir=grader.WORK, prefix="text_")
        jobs = []
        for bi, b in enumerate(blurs or []):     # blur/mosaic layer នីមួយៗ មាន mask ផ្ទាល់ខ្លួន
            s0 = max(0.0, float(b["start"])); s1 = min(dur, float(b["end"]))
            if s1 - s0 < 0.05:
                continue
            jobs.append({"i": bi, "dir": tempfile.mkdtemp(dir=grader.WORK, prefix="mask_"), "start": s0, "end": s1,
                         "mode": b.get("mode"), "strength": b.get("strength", 50),
                         "frames": int(round((s1 - s0) * fps)) + 2})
        crf = {"high": 16, "normal": 19, "small": 23}.get(opts.get("quality", "high"), 16)
        EXPORT.clear()
        EXPORT.update(out=out, dir=folder, jobs=jobs, t0=t0, chain=_chain(preset_id, intensity, auto, adj),
                      clips=clips, W=W, H=H, fps=fps, crf=crf)
        # អក្សរ៖ គូរតាមទំហំ export (រហូតដល់ 2K) — 4K ពង្រីកពី 2K ដើម្បីកុំឲ្យយឺតពេក
        k = min(1.0, 1440 / min(W, H))
        tw, th = round(W * k / 2) * 2, round(H * k / 2) * 2
        mw = min(480, W); mh = max(2, round(mw * H / W / 2) * 2)
        return {"w": tw, "h": th, "fps": fps, "t0": t0, "frames": n, "mw": mw, "mh": mh, "outW": W, "outH": H,
                "masks": [{"i": j["i"], "start": j["start"], "frames": j["frames"]} for j in jobs]}

    @staticmethod
    def _save_frames(folder, prefix, start, frames):
        """រក្សា frame PNG — "=" មានន័យថាដូច frame មុន (មិនបាច់ផ្ញើម្តងទៀត → export លឿន)"""
        for i, data in enumerate(frames):
            path = os.path.join(folder, f"{prefix}_{start + i:05d}.png")
            if data == "=":
                prev = os.path.join(folder, f"{prefix}_{start + i - 1:05d}.png")
                try:
                    os.link(prev, path)
                except OSError:
                    shutil.copyfile(prev, path)
                continue
            with open(path, "wb") as f:
                f.write(base64.b64decode(data.split(",", 1)[1]))
        return True

    def export_mask_frames(self, job, start, frames):
        return self._save_frames(EXPORT["jobs"][job]["dir"], "m", start, frames)

    def export_frames(self, start, frames):
        return self._save_frames(EXPORT["dir"], "f", start, frames)

    def export_finish(self):
        try:
            grader.export_project({sid: src["path"] for sid, src in SOURCES.items()}, EXPORT["clips"],
                                  EXPORT["W"], EXPORT["H"], EXPORT["fps"], EXPORT["chain"], EXPORT["dir"],
                                  EXPORT["t0"], EXPORT["out"], EXPORT.get("jobs"), crf=EXPORT.get("crf", 16))
        finally:
            shutil.rmtree(EXPORT["dir"], ignore_errors=True)
            for j in EXPORT.get("jobs") or []:
                shutil.rmtree(j["dir"], ignore_errors=True)
        out = EXPORT["out"]
        if os.name == "nt":
            subprocess.Popen(["explorer", "/select,", os.path.normpath(out)])
        return out


QUIT = {"ok": False}


def _set_app_id():
    """Windows taskbar៖ ឲ្យ app មាន icon ផ្ទាល់ខ្លួន (មិនមែន icon របស់ Python)"""
    if os.name != "nt":
        return
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("AIVideoGrader.App")
    except Exception as e:  # noqa: BLE001
        print(f"app id: {e}")


def _win32_set_icon(ico):
    """Win32៖ ដាក់ icon លើគ្រប់វិនដូរបស់ process នេះ (មិនពឹងលើចំណងជើង)"""
    import ctypes
    from ctypes import wintypes
    u = ctypes.windll.user32
    u.LoadImageW.restype = wintypes.HANDLE
    u.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT, ctypes.c_int, ctypes.c_int, wintypes.UINT]
    u.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    u.SendMessageW.restype = ctypes.c_ssize_t
    u.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    big = u.LoadImageW(None, ico, 1, u.GetSystemMetrics(11), u.GetSystemMetrics(12), 0x10)
    small = u.LoadImageW(None, ico, 1, u.GetSystemMetrics(49), u.GetSystemMetrics(50), 0x10)
    pid, found = os.getpid(), []
    PROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cb(hwnd, _):
        p_ = wintypes.DWORD()
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(p_))
        if p_.value == pid and u.IsWindowVisible(hwnd):
            found.append(hwnd)
        return True
    u.EnumWindows(PROC(cb), 0)
    for h in found:
        if small:
            u.SendMessageW(h, 0x80, 0, small)      # WM_SETICON ICON_SMALL → របារចំណងជើង
        if big:
            u.SendMessageW(h, 0x80, 1, big)        # ICON_BIG → taskbar / Alt+Tab
    return len(found)


def _set_window_icon():
    """ដាក់ logo របស់ app នៅលើរបារចំណងជើង និង taskbar (Windows) — ធ្វើច្រើនដង ព្រោះ pywebview អាចប្តូរវិញ"""
    if os.name != "nt":
        return
    ico = os.path.join(HERE, "icon.ico")
    if not os.path.exists(ico):
        print("window icon: icon.ico not found")
        return
    for delay in (0.3, 1.0, 2.5, 5.0):
        time.sleep(delay)
        ok = False
        try:                                        # ១) WinForms (pywebview លើ Windows)
            from System import Action               # noqa: PLC0415  (pythonnet)
            from System.Drawing import Icon as NetIcon  # noqa: PLC0415
            form = WINDOW.native
            if form is not None:
                def apply():
                    form.Icon = NetIcon(ico)
                    form.ShowIcon = True
                form.Invoke(Action(apply))
                ok = True
        except Exception as e:  # noqa: BLE001
            if delay == 0.3:
                print(f"window icon (winforms): {e}")
        try:                                        # ២) Win32
            n = _win32_set_icon(ico)
            ok = ok or n > 0
        except Exception as e:  # noqa: BLE001
            if delay == 0.3:
                print(f"window icon (win32): {e}")
        if delay == 0.3:
            print(f"window icon set: {ok}")


def _on_closing():
    """ចុច ✕ → មិនបិទភ្លាម; បង្ហាញផ្ទាំងសួរបញ្ជាក់ក្នុង app (ការពារច្រឡំដៃ)"""
    if QUIT["ok"]:
        return True
    threading.Thread(target=lambda: _js("askClose()"), daemon=True).start()
    return False


def _js(code):
    try:
        WINDOW.evaluate_js(code)
    except Exception as e:  # noqa: BLE001
        print(f"js call failed: {e}")
        QUIT["ok"] = True
        WINDOW.destroy()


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
    _set_app_id()
    WINDOW = webview.create_window("AI Video Grader", html=html, js_api=Api(),
                                   width=1360, height=860, min_size=(1000, 660),
                                   background_color="#0a0d14")
    try:
        WINDOW.events.closing += _on_closing      # ❓ សួរបញ្ជាក់មុនបិទ app
    except Exception as e:  # noqa: BLE001
        print(f"close confirm unavailable: {e}")
    try:
        webview.start(_set_window_icon, icon=os.path.join(HERE, "icon.ico"))   # រត់ក្រោយវិនដូបើក
    except TypeError:
        webview.start(_set_window_icon)
    os._exit(0)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001
        show_error(f"មាន error៖\n\n{e}\n\nសូមផ្ញើ file app.log ទៅ Claude")
        raise
