"""
ម៉ាស៊ីនកែពណ៌ offline — ប្រើ FFmpeg ទាំងស្រុង មិនត្រូវការ internet ឬ API
- Preset មកពី folder presets/*.json (មកជាមួយ app, update តាម GitHub)
- Preset របស់អ្នកប្រើ៖ file .cube (LUT) ក្នុង folder my_presets/
"""
import glob
import json
import os
import re
import shutil
import subprocess
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PRESET_DIR = os.path.join(HERE, "presets", "color")
USER_DIR = os.path.join(HERE, "my_presets")
WORK = tempfile.mkdtemp(prefix="avg_")          # កន្លែងធ្វើការបណ្តោះអាសន្ន
NO_WINDOW = 0x08000000 if os.name == "nt" else 0  # កុំឲ្យលោតផ្ទាំង cmd

USER_COLORS = [["#6d28d9", "#db2777"], ["#0369a1", "#22d3ee"], ["#15803d", "#a3e635"],
               ["#b91c1c", "#fb923c"], ["#4338ca", "#a78bfa"]]


def _run(args, **kw):
    return subprocess.run(args, capture_output=True, text=True, cwd=WORK,
                          creationflags=NO_WINDOW, **kw)


def check_ffmpeg():
    return shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


# ---------------------------------------------------------------- presets
def load_presets():
    """ត្រឡប់ list នៃ preset៖ {id, name, icon, colors, filter}"""
    presets = []
    for path in sorted(glob.glob(os.path.join(PRESET_DIR, "*.json"))):
        try:
            with open(path, encoding="utf-8") as f:
                p = json.load(f)
            presets.append({"id": os.path.splitext(os.path.basename(path))[0],
                            "name": p["name"], "icon": p.get("icon", "🎨"),
                            "colors": p.get("colors", ["#334155", "#64748b"]),
                            "filter": p["filter"], "user": False})
        except (OSError, ValueError, KeyError) as e:
            print(f"preset error {path}: {e}")

    os.makedirs(USER_DIR, exist_ok=True)
    cubes = sorted(glob.glob(os.path.join(USER_DIR, "*.cube")) +
                   glob.glob(os.path.join(USER_DIR, "*.CUBE")))
    for i, path in enumerate(dict.fromkeys(cubes)):
        safe = f"user_{i}.cube"  # ចម្លងទៅឈ្មោះសាមញ្ញ ដើម្បីកុំឲ្យ path ខ្មែរ/ដកឃ្លា បង្កបញ្ហា
        shutil.copy2(path, os.path.join(WORK, safe))
        name = os.path.splitext(os.path.basename(path))[0].replace("_", " ")
        presets.append({"id": f"user:{i}", "name": name, "icon": "🎨",
                        "colors": USER_COLORS[i % len(USER_COLORS)],
                        "filter": f"lut3d={safe}", "user": True})
    return presets


# ---------------------------------------------------------------- video
def video_duration(video_path):
    """ប្រវែងរូបភាព video ពិតប្រាកដ (ទូរស័ព្ទច្រើនមានសំឡេងវែងជាងរូប → កុំឲ្យចុងដុំខ្វះរូប)"""
    try:
        r = _run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=duration,nb_frames,r_frame_rate",
                  "-of", "json", video_path], check=True)
        st = json.loads(r.stdout)["streams"][0]
        d = float(st.get("duration") or 0)
        if d > 0:
            return min(d, get_duration(video_path))
    except Exception:  # noqa: BLE001
        pass
    return get_duration(video_path)


def get_duration(video_path):
    out = _run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1", video_path], check=True)
    return float(out.stdout.strip())


_COLOR = {}
HDR_TRC = ("smpte2084", "arib-std-b67")
TONEMAP = {   # HLG (ទូរស័ព្ទភាគច្រើន) បំប្លែងផ្ទាល់; HDR10/PQ ប្រើ tonemap mobius ការពារកន្លែងភ្លឺ
    "arib-std-b67": "zscale=t=bt709:p=bt709:m=bt709:r=tv:npl=100,format=yuv420p",
    "smpte2084": ("zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,"
                  "tonemap=tonemap=mobius:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p"),
}


def color_info(video_path):
    """ព័ត៌មានពណ៌របស់ video (HDR? full range? BT.709?) — cache"""
    if video_path in _COLOR:
        return _COLOR[video_path]
    info = {}
    try:
        r = _run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                  "stream=pix_fmt,color_space,color_transfer,color_primaries,color_range",
                  "-of", "json", video_path])
        info = json.loads(r.stdout)["streams"][0]
    except Exception:  # noqa: BLE001
        pass
    info["hdr"] = info.get("color_transfer") in HDR_TRC
    _COLOR[video_path] = info
    return info


def pre_filter(video_path):
    """filter មុនគេបង្អស់៖ បំប្លែង HDR (ទូរស័ព្ទ) → ពណ៌ធម្មតា (SDR BT.709)"""
    ci = color_info(video_path)
    return TONEMAP[ci["color_transfer"]] + "," if ci.get("hdr") else ""


def out_color_flags(video_path):
    """ចម្លង tag ពណ៌ពី video ដើម ដើម្បីកុំឲ្យ video ដែល export ភ្លឺ/ស្លេកខុសពីដើមក្នុង player ផ្សេង"""
    ci = color_info(video_path)
    if ci.get("hdr"):
        return ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]
    flags = []
    for key, flag in (("color_space", "-colorspace"), ("color_primaries", "-color_primaries"),
                      ("color_transfer", "-color_trc"), ("color_range", "-color_range")):
        v = ci.get(key)
        if v and v not in ("unknown", "reserved"):
            flags += [flag, v]
    return flags


def extract_frames(video_path, count=3, width=960):
    duration = get_duration(video_path)
    folder = tempfile.mkdtemp(dir=WORK, prefix="frames_")
    paths = []
    for i in range(count):
        t = duration * (i + 1) / (count + 1)
        p = os.path.join(folder, f"frame_{i}.jpg")
        _run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", video_path,
              "-frames:v", "1", "-vf", f"{pre_filter(video_path)}scale={width}:-2", "-q:v", "2", p], check=True)
        paths.append(p)
    return paths


def make_thumb(frame, width=240):
    out = frame.replace(".jpg", "_thumb.jpg")
    _run(["ffmpeg", "-y", "-loglevel", "error", "-i", frame, "-vf", f"scale={width}:-2",
          "-q:v", "4", out], check=True)
    return out


# ---------------------------------------------------------------- auto
def analyze(frames):
    """វាស់ពន្លឺ និងពណ៌លើស (color cast) ជាមធ្យមពី frame ទាំងអស់"""
    ys, us, vs = [], [], []
    for fr in frames:
        r = _run(["ffmpeg", "-loglevel", "error", "-i", fr, "-vf",
                  "signalstats,metadata=print:file=-", "-f", "null", "-"])
        txt = r.stdout
        for key, arr in (("YAVG", ys), ("UAVG", us), ("VAVG", vs)):
            m = re.search(rf"lavfi\.signalstats\.{key}=([\d.]+)", txt)
            if m:
                arr.append(float(m.group(1)))
    avg = lambda a, d: sum(a) / len(a) if a else d  # noqa: E731
    return {"y": avg(ys, 118), "u": avg(us, 128), "v": avg(vs, 128)}


def auto_filter(stats):
    """បង្កើត filter កែពន្លឺ + white balance ដោយស្វ័យប្រវត្តិ"""
    clamp = lambda x, a: max(-a, min(a, x))  # noqa: E731
    bright = clamp((118 - stats["y"]) / 255 * 0.5, 0.08)
    # U ខ្ពស់ = ពណ៌ខៀវលើស, V ខ្ពស់ = ពណ៌ក្រហមលើស
    bm = clamp(-(stats["u"] - 128) / 128 * 0.8, 0.1)
    rm = clamp(-(stats["v"] - 128) / 128 * 0.8, 0.1)
    parts = []
    if abs(bright) > 0.01:
        parts.append(f"eq=brightness={bright:.3f}")
    if abs(bm) > 0.01 or abs(rm) > 0.01:
        parts.append(f"colorbalance=rm={rm:.3f}:bm={bm:.3f}")
    return ",".join(parts)


# ---------------------------------------------------------------- build
def build_chain(preset_filter, intensity=100, auto=""):
    """ផ្គុំ filter៖ auto-correct → preset ដែលលាយតាមកម្រិតខ្លាំង"""
    a = max(0, min(100, int(intensity))) / 100
    head = f"{auto}," if auto else ""
    if a >= 0.99:
        return f"{head}format=yuv444p,{preset_filter},format=yuv444p"
    if a <= 0.01:
        return f"{head}null" if not auto else auto
    return (f"{head}format=yuv444p,split[o][g];[g]{preset_filter},format=yuv444p[f];"
            f"[f][o]blend=all_mode=normal:all_opacity={a:.2f}")


def apply_to_image(image_path, chain, out_path):
    r = _run(["ffmpeg", "-y", "-loglevel", "error", "-i", image_path, "-vf", chain,
              "-q:v", "3", out_path])
    if r.returncode != 0:
        raise RuntimeError(r.stderr[-400:])
    return out_path


def apply_to_video(video_path, chain, out_path):
    """Export video ពេញ (រក្សាសំឡេងដើម)"""
    r = _run(["ffmpeg", "-y", "-loglevel", "error", "-i", video_path, "-vf", pre_filter(video_path) + chain,
              "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
              *out_color_flags(video_path), "-c:a", "copy", out_path])
    if r.returncode != 0:  # បើ copy សំឡេងមិនបាន (ឧ. ទម្រង់ចាស់) បំប្លែងជា AAC
        r = _run(["ffmpeg", "-y", "-loglevel", "error", "-i", video_path, "-vf", pre_filter(video_path) + chain,
                  "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                  "-pix_fmt", "yuv420p", *out_color_flags(video_path), "-c:a", "aac", "-b:a", "192k", out_path])
    if r.returncode != 0:
        raise RuntimeError(r.stderr[-500:])
    return out_path


# ---------------------------------------------------------------- text / export
def video_info(video_path):
    """ទំហំបង្ហាញ (គិតការបង្វិលទូរស័ព្ទ), fps, ប្រវែង"""
    r = _run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
              "stream=width,height,r_frame_rate:stream_tags=rotate:stream_side_data=rotation",
              "-of", "json", video_path], check=True)
    st = json.loads(r.stdout)["streams"][0]
    w, h = int(st["width"]), int(st["height"])
    rot = st.get("tags", {}).get("rotate")
    for sd in st.get("side_data_list", []) or []:
        rot = sd.get("rotation", rot)
    if rot is not None and abs(int(float(rot))) % 180 == 90:
        w, h = h, w
    num, den = (st.get("r_frame_rate") or "30/1").split("/")
    fps = float(num) / float(den or 1) if float(num) else 30.0
    if not 1 <= fps <= 120:
        fps = 30.0
    return {"w": w, "h": h, "fps": round(fps, 3), "duration": video_duration(video_path),
            "hdr": bool(color_info(video_path).get("hdr"))}


def make_proxy(video_path, progress=None):
    """Video សម្រាប់ preview ក្នុង app (export នៅតែប្រើ video ដើម)៖
    H.264 main ≤1280px, frame rate ថេរ (CFR), keyframe រៀងរាល់ ០.៥ វិនាទី, HDR → SDR
    → ចាក់រលូនលើ Windows សូម្បី video ទូរស័ព្ទ VFR / HEVC / 10-bit"""
    out = os.path.join(WORK, f"proxy_{abs(hash(video_path)) % 10**10}.mp4")
    if os.path.exists(out):
        return out
    info = video_info(video_path)
    fps = max(10.0, min(30.0, info["fps"] or 30.0))      # preview ≤30fps → ស្រាលសម្រាប់កុំព្យូទ័រ
    vf = (pre_filter(video_path) +
          f"fps={fps:.3f},scale='if(gt(iw,ih),min(1280,iw),-2)':'if(gt(iw,ih),-2,min(1280,ih))':flags=bicubic,format=yuv420p")
    tmp = out + ".part.mp4"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-nostats", "-progress", "pipe:1", "-i", video_path,
           "-map", "0:v:0", "-map", "0:a:0?", "-vf", vf,
           "-c:v", "libx264", "-preset", "veryfast", "-tune", "fastdecode", "-profile:v", "main", "-crf", "21",
           "-g", str(max(1, round(fps / 2))), "-keyint_min", str(max(1, round(fps / 2))), "-sc_threshold", "0", "-bf", "0",
           "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
           "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2", "-movflags", "+faststart", tmp]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=WORK,
                         creationflags=NO_WINDOW)
    dur = max(0.1, info["duration"])
    for line in p.stdout:
        if line.startswith("out_time_us=") and progress:
            try:
                progress(min(0.99, int(line.split("=", 1)[1]) / 1e6 / dur))
            except ValueError:
                pass
    err = p.stderr.read()
    if p.wait() != 0 or not os.path.exists(tmp):
        raise RuntimeError(err[-300:])
    os.replace(tmp, out)
    if progress:
        progress(1.0)
    return out


def frame_at(video_path, t, width=960):
    out = os.path.join(WORK, f"at_{int(t * 1000)}_{os.getpid()}.jpg")
    # នៅចុង video ពេលខ្លះគ្មាន frame → ថយក្រោយបន្តិចៗរហូតឃើញ
    for back in (0, 0.15, 0.5, 1.0, 2.0):
        if os.path.exists(out):
            os.remove(out)
        _run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{max(0, t - back):.3f}", "-i", video_path,
              "-frames:v", "1", "-vf", f"{pre_filter(video_path)}scale={width}:-2", "-q:v", "2", out])
        if os.path.exists(out) and os.path.getsize(out) > 0:
            return out
    raise RuntimeError("មិនអាចយករូបពី video នៅពេលនេះបានទេ")


def _blur_filter(mode, strength, W, H):
    st = max(0.0, min(1.0, (strength if strength is not None else 50) / 100))
    base = min(W, H)
    if mode == "mosaic":
        k = max(3, round(base / 36 * (0.4 + 2 * st)))
        return f"scale={max(1, W // k)}:{max(1, H // k)},scale={W}:{H}:flags=neighbor"
    r = max(2, min(base // 2 - 1, round(base / 28 * (0.3 + 1.7 * st))))
    return f"boxblur=luma_radius={r}:luma_power=2:chroma_radius={max(1, min(r, base // 4 - 1))}:chroma_power=2"


def has_audio(video_path):
    r = _run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", video_path])
    return bool(r.stdout.strip())


def clips_edited(clips, duration):
    """True បើ video ត្រូវបានកាត់ (មិនមែនមួយដុំពេញ)"""
    if not clips:
        return False
    if len(clips) == 1 and clips[0]["in"] <= 0.01 and clips[0]["out"] >= duration - 0.05:
        return False
    return True


def export_full(video_path, color_chain, text_dir, fps, t0, out_path, blur_jobs=None, size=None, clips=None):
    """Export៖ កាត់/តភ្ជាប់ → ពណ៌ → blur/mosaic (layer នីមួយៗ មាន mask) → អក្សរ/sticker"""
    has_text = bool(text_dir) and bool(glob.glob(os.path.join(text_dir, "f_*.png")))
    jobs = [j for j in (blur_jobs or []) if glob.glob(os.path.join(j["dir"], "m_*.png"))]
    cut = clips_edited(clips, get_duration(video_path))
    if not has_text and not jobs and not cut:
        return apply_to_video(video_path, color_chain or "null", out_path)
    W, H = size
    inputs = ["-i", video_path]
    fc, audio_map = [], ["-map", "0:a?"]
    vsrc = "0:v"
    if cut:                                             # ✂️ កាត់ video ហើយតភ្ជាប់ដុំដែលរក្សាទុក
        k, aud = len(clips), has_audio(video_path)
        fc.append(f"[0:v]split={k}" + "".join(f"[vs{i}]" for i in range(k)) if k > 1 else "[0:v]null[vs0]")
        if aud:
            fc.append(f"[0:a]asplit={k}" + "".join(f"[as{i}]" for i in range(k)) if k > 1 else "[0:a]anull[as0]")
        pads = ""
        for i, c in enumerate(clips):
            a, b = float(c["in"]), float(c["out"])
            fc.append(f"[vs{i}]trim=start={a:.3f}:end={b:.3f},setpts=PTS-STARTPTS[vc{i}]")
            if aud:
                fc.append(f"[as{i}]atrim=start={a:.3f}:end={b:.3f},asetpts=PTS-STARTPTS[ac{i}]")
            pads += f"[vc{i}]" + (f"[ac{i}]" if aud else "")
        fc.append(f"{pads}concat=n={k}:v=1:a={1 if aud else 0}[vcat]" + ("[acat]" if aud else ""))
        vsrc = "vcat"
        audio_map = ["-map", "[acat]"] if aud else []
    fc.append(f"[{vsrc}]{pre_filter(video_path)}{color_chain or 'null'},format=yuv444p[c0]")
    cur, idx = "c0", 1
    for n, j in enumerate(jobs):
        s0, s1 = float(j["start"]), float(j["end"])
        inputs += ["-framerate", f"{fps}", "-i", os.path.join(j["dir"], "m_%05d.png")]
        fc += [f"[{cur}]split=2[a{n}][s{n}]",
               f"[s{n}]trim=start={s0:.3f}:end={s1:.3f},setpts=PTS-STARTPTS,"
               f"{_blur_filter(j.get('mode'), j.get('strength'), W, H)},format=yuv444p[fx{n}]",
               f"[{idx}:v]scale={W}:{H},format=gray[m{n}]",
               f"[fx{n}][m{n}]alphamerge,setpts=PTS+{s0:.3f}/TB[ov{n}]",
               f"[a{n}][ov{n}]overlay=0:0:eof_action=pass:format=auto[b{n}]"]
        cur, idx = f"b{n}", idx + 1
    if has_text:
        inputs += ["-framerate", f"{fps}", "-i", os.path.join(text_dir, "f_%05d.png")]
        fc += [f"[{idx}:v]format=rgba,setpts=PTS+{t0:.3f}/TB[t]",
               f"[{cur}][t]overlay=0:0:eof_action=pass:format=auto[ct]"]
        cur = "ct"
    fc.append(f"[{cur}]format=yuv420p[v]")
    base = ["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(fc),
            "-map", "[v]", *audio_map, "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
            *out_color_flags(video_path)]
    r = _run(base + (["-c:a", "aac", "-b:a", "192k"] if cut else ["-c:a", "copy"]) + [out_path])
    if r.returncode != 0:
        r = _run(base + ["-c:a", "aac", "-b:a", "192k", out_path])
    if r.returncode != 0:
        raise RuntimeError(r.stderr[-600:])
    return out_path


def prepare_image(path, max_side=1200):
    """បំប្លែងរូប (PNG/JPG/WEBP/GIF) ទៅ PNG តូចល្មម រក្សា background ថ្លា"""
    out = os.path.join(WORK, f"img_{abs(hash(path)) % 10**8}.png")
    r = _run(["ffmpeg", "-y", "-loglevel", "error", "-i", path, "-frames:v", "1", "-vf",
              f"scale='min({max_side},iw)':'min({max_side},ih)':force_original_aspect_ratio=decrease",
              out])
    if r.returncode != 0 or not os.path.exists(out):
        raise RuntimeError("មិនអាចបើករូបភាពនេះបានទេ")
    return out


def load_text_templates():
    out = []
    def num(p_):                               # តម្រៀបតាមលេខ (2 មុន 10, 10 មុន 100)
        b = os.path.basename(p_)
        n = b.split("_", 1)[0]
        return (int(n) if n.isdigit() else 9999, b)
    for path in sorted(glob.glob(os.path.join(HERE, "presets", "text", "*.json")), key=num):
        try:
            with open(path, encoding="utf-8") as f:
                t = json.load(f)
            t["id"] = os.path.splitext(os.path.basename(path))[0]
            out.append(t)
        except (OSError, ValueError) as e:
            print(f"text template error {path}: {e}")
    return out


# ---------------------------------------------------------------- adjust
ADJUST_KEYS = ("light", "contrast", "saturation", "vibrance", "warmth", "tint",
               "highlights", "shadows", "fade", "sharpen", "vignette", "grain")


def adjust_filter(adj):
    """បំប្លែង slider (-100..100 ឬ 0..100) ទៅជា FFmpeg filter"""
    if not adj:
        return ""
    g = lambda k: max(-100.0, min(100.0, float(adj.get(k, 0) or 0))) / 100  # noqa: E731
    parts = []
    light, con, sat = g("light"), g("contrast"), g("saturation")
    if light or con or sat:
        parts.append(f"eq=brightness={light * 0.25:.3f}:contrast={1 + con * 0.6:.3f}:saturation={1 + sat:.3f}")
    if g("vibrance"):
        parts.append(f"vibrance=intensity={g('vibrance') * 0.8:.3f}")
    w, t = g("warmth") * 0.2, g("tint") * 0.15
    if w or t:
        parts.append(f"colorbalance=rs={w:.3f}:rm={w:.3f}:rh={w * 0.6:.3f}"
                     f":bs={-w:.3f}:bm={-w:.3f}:bh={-w * 0.6:.3f}"
                     f":gs={-t:.3f}:gm={-t:.3f}:gh={-t * 0.6:.3f}")
    hi, sh, fade = g("highlights"), g("shadows"), max(0.0, g("fade"))
    if hi or sh or fade:
        c = lambda v: min(1.0, max(0.0, v))  # noqa: E731
        y0 = c(fade * 0.18)
        y25 = c(0.25 + sh * 0.12 + fade * 0.06)
        y75 = c(0.75 + hi * 0.12)
        y1 = c(1 + min(0.0, hi) * 0.12 - fade * 0.04)
        parts.append(f"curves=all='0/{y0:.3f} 0.25/{y25:.3f} 0.5/0.5 0.75/{y75:.3f} 1/{y1:.3f}'")
    if g("sharpen") > 0:
        parts.append(f"unsharp=5:5:{g('sharpen') * 1.5:.2f}:5:5:0")
    if g("vignette") > 0:
        parts.append(f"vignette=angle={0.15 + g('vignette') * 0.75:.3f}")
    if g("grain") > 0:
        parts.append(f"noise=alls={g('grain') * 25:.0f}:allf=t")
    return ",".join(parts)


def full_chain(preset_filter, intensity, auto, adj):
    """auto → preset (លាយតាមកម្រិត) → adjust; None បើគ្មានអ្វីកែ"""
    extra = adjust_filter(adj)
    if preset_filter:
        base = build_chain(preset_filter, intensity, auto)
    else:
        base = auto
    chain = ",".join(x for x in (base, extra) if x)
    return chain or None


# ---------------------------------------------------------------- live preview LUT
_SPATIAL = re.compile(r"(?<![\w])(vignette|noise|unsharp)=[^,;\[]*")


def make_lut(chain, level=8):
    """បំប្លែងការកែពណ៌ទាំងមូលទៅជា Hald CLUT (64³ ពណ៌) សម្រាប់ preview ពេលចាក់ video (GPU)
    ត្រឡប់ (path PNG, កម្រិត vignette)"""
    vig = 0.0
    for m in re.finditer(r"vignette=(?:angle=)?([^,;:\[]+)", chain or ""):
        expr = m.group(1).strip()
        try:
            val = float(eval(expr, {"__builtins__": {}}, {"PI": 3.141592653589793}))  # noqa: S307 — តែលេខ/PI
        except Exception:  # noqa: BLE001
            val = 0.628
        vig = max(vig, val)
    flat = _SPATIAL.sub("null", chain or "null")
    out = os.path.join(WORK, f"lut_{abs(hash(flat)) % 10**10}.png")
    if not os.path.exists(out):
        r = _run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"haldclutsrc=level={level}",
                  "-vf", f"{flat},format=rgb24", "-frames:v", "1", out])
        if r.returncode != 0:
            raise RuntimeError(r.stderr[-300:])
    return out, vig


# ---------------------------------------------------------------- project export (video ច្រើន)
RES_SHORT = {"720": 720, "1080": 1080, "1440": 1440, "2160": 2160}


def output_size(canvas_w, canvas_h, res):
    """ទំហំ export តាមជម្រើស (original / 720 / 1080 / 1440(2K) / 2160(4K)) — រក្សាសមាមាត្រ canvas"""
    if str(res) not in RES_SHORT:
        return canvas_w - canvas_w % 2, canvas_h - canvas_h % 2
    short = RES_SHORT[str(res)]
    k = short / min(canvas_w, canvas_h)
    w, h = round(canvas_w * k / 2) * 2, round(canvas_h * k / 2) * 2
    return w, h


def _atempo(speed):
    """atempo មួយជាន់គាំទ្រ 0.5–2.0 → ផ្គុំច្រើនជាន់សម្រាប់ 0.25x–4x"""
    parts, s = [], float(speed)
    while s > 2.0:
        parts.append("atempo=2.0"); s /= 2.0
    while s < 0.5:
        parts.append("atempo=0.5"); s /= 0.5
    if abs(s - 1.0) > 1e-3:
        parts.append(f"atempo={s:.5f}")
    return ",".join(parts) or "anull"


def clip_duration(c):
    return (float(c["out"]) - float(c["in"])) / max(0.05, float(c.get("speed", 1) or 1))


# ======================= ✨ Effect និង 🔀 Transition (ដុំ video) =======================
# ត្រូវគ្នានឹង preview ក្នុង ui.html (clipFx) — ពេល t = វិនាទីក្នុងដុំ video (ក្រោយល្បឿន)
EFFECTS = ("zoomin", "zoomout", "pulse", "shake", "mirror", "bw", "sepia", "blur")
# 🔀 Transition ត្រួតគ្នា (ដូច CapCut)៖ ចុងដុំ A លាយជាមួយដើមដុំ B — ប្រើ xfade របស់ ffmpeg
TRANSITIONS = ("fade", "fadeblack", "fadewhite", "fadegrays", "zoomin", "slideleft", "slideright", "slideup",
               "slidedown", "wipeleft", "wiperight", "smoothleft", "smoothup", "circleopen", "circleclose",
               "vertopen", "horzopen", "radial", "pixelize", "hblur", "diagtl", "squeezeh")
OLD_TR = {"white": "fadewhite", "zoom": "zoomin", "blur": "hblur"}


def trans_overlap(clips, i):
    """រយៈពេលត្រួតគ្នារវាងដុំ i និង i+1 (0 បើគ្មាន transition)"""
    if i < 0 or i >= len(clips) - 1:
        return 0.0, None
    tr = clips[i].get("tr") or {}
    t = OLD_TR.get(tr.get("type"), tr.get("type"))
    if t not in TRANSITIONS:
        return 0.0, None
    d = max(0.1, min(2.0, float(tr.get("d", 0.8) or 0.8)))
    return round(min(d, clip_duration(clips[i]) * 0.5, clip_duration(clips[i + 1]) * 0.5), 3), t


def project_duration(clips):
    return sum(clip_duration(c) for c in clips) - sum(trans_overlap(clips, i)[0] for i in range(len(clips) - 1))


def trans_half(clips, i):                  # transition ចាស់ (មិនត្រួត) — លែងប្រើ
    return 0.0, None


def join_graph(n, W, H, fps, clips, any_audio, vlab, alab):
    """តភ្ជាប់ដុំ video៖ មាន transition → xfade/acrossfade (ត្រួតគ្នា), គ្មាន → concat"""
    fc, cv, ca = [], vlab(0), alab(0)
    D = clip_duration(clips[0])
    for i in range(1, n):
        d, t = trans_overlap(clips, i - 1)
        nv, na = vlab(i), alab(i)
        if t:
            fc.append(f"[{cv}][{nv}]xfade=transition={t}:duration={d:.3f}:offset={D - d:.3f}[jv{i}]")
            if any_audio:
                fc.append(f"[{ca}][{na}]acrossfade=d={d:.3f}:c1=tri:c2=tri[ja{i}]")
            D += clip_duration(clips[i]) - d
        else:
            fc.append(f"[{cv}]" + (f"[{ca}]" if any_audio else "") + f"[{nv}]" + (f"[{na}]" if any_audio else "") +
                      f"concat=n=2:v=1:a={1 if any_audio else 0}[jv{i}]" + (f"[ja{i}]" if any_audio else ""))
            D += clip_duration(clips[i])
        cv, ca = f"jv{i}", f"ja{i}"
    return fc, cv, ca, D


def clip_fx_graph(i, clips, W, H, fps, src_label):
    """filter graph សម្រាប់ effect + transition របស់ដុំទី i → (បន្ទាត់ filter, label ចេញ)"""
    c, L = clips[i], clip_duration(clips[i])
    ho, to = trans_half(clips, i)          # ចេញ (ចុងដុំ)
    hi, ti = trans_half(clips, i - 1)      # ចូល (ដើមដុំ)
    fx = c.get("fx") if c.get("fx") in EFFECTS else None
    if not (fx or to or ti):
        return [], src_label
    P = f"clip((t-{L - ho:.4f})/{max(ho, 1e-3):.4f},0,1)" if to else "0"      # ដំណើរចេញ 0→1
    Q = f"(1-clip(t/{max(hi, 1e-3):.4f},0,1))" if ti else "0"                 # ដំណើរចូល 1→0
    chain, lines, cur = [], [], src_label
    if fx == "bw":
        chain.append("hue=s=0")
    elif fx == "sepia":
        chain.append("colorchannelmixer=.393:.769:.189:0:.349:.686:.168:0:.272:.534:.131,noise=alls=10:allf=t")
    elif fx == "mirror":
        chain.append("hflip")
    elif fx == "blur":
        chain.append(f"gblur=sigma={max(1.0, W / 150):.2f}")
    # zoom / ញ័រ
    Z = []
    if fx == "zoomin":
        Z.append(f"(1+0.15*t/{L:.4f})")
    elif fx == "zoomout":
        Z.append(f"(1.15-0.15*t/{L:.4f})")
    elif fx == "pulse":
        Z.append("(1+0.06*abs(sin(t*PI)))")
    elif fx == "shake":
        Z.append("1.08")
    if to == "zoom":
        Z.append(f"(1+0.6*pow({P},2))")
    if ti == "zoom":
        Z.append(f"(1+0.6*pow({Q},2))")
    if Z:
        z = "*".join(Z)
        dx = f"({W}*0.015*sin(t*41)+{W}*0.01*sin(t*17))" if fx == "shake" else "0"
        dy = f"({H}*0.015*cos(t*37))" if fx == "shake" else "0"
        chain += [f"scale=w='2*trunc({W}*{z}/2)':h='2*trunc({H}*{z}/2)':eval=frame:flags=bicubic",
                  f"crop={W}:{H}:x='clip((iw-{W})/2-{dx},0,iw-{W})':y='clip((ih-{H})/2-{dy},0,ih-{H})'"]
    if chain:
        lines.append(f"[{cur}]{','.join(chain)},format=yuv420p[fxa{i}]"); cur = f"fxa{i}"
    # រអិល (slide) — ដាក់លើផ្ទៃខ្មៅ
    X, Y = [], []
    if to == "slideleft":
        X.append(f"-{W}*{P}")
    if ti == "slideleft":
        X.append(f"{W}*{Q}")
    if to == "slideup":
        Y.append(f"-{H}*{P}")
    if ti == "slideup":
        Y.append(f"{H}*{Q}")
    if X or Y:
        lines += [f"color=black:s={W}x{H}:r={fps}:d={L + 0.5:.3f},format=yuv420p[bg{i}]",
                  f"[bg{i}][{cur}]overlay=x='{'+'.join(X) or '0'}':y='{'+'.join(Y) or '0'}':eval=frame:shortest=1,"
                  f"format=yuv420p[fxs{i}]"]
        cur = f"fxs{i}"
    # Blur transition
    K = [x for x, on in ((P.replace("t", "T"), to == "blur"), (Q.replace("t", "T"), ti == "blur")) if on]
    if K:
        k = f"max({','.join(K)},0)" if len(K) == 2 else K[0]
        lines += [f"[{cur}]split=2[bA{i}][bB{i}]", f"[bB{i}]gblur=sigma={max(2.0, W / 40):.2f}[bC{i}]",
                  f"[bA{i}][bC{i}]blend=all_expr='A*(1-{k})+B*{k}'[fxb{i}]"]
        cur = f"fxb{i}"
    # Fade ខ្មៅ / ស
    F = []
    if ti in ("fade", "white"):
        F.append(f"fade=t=in:st=0:d={hi:.4f}:color={'white' if ti == 'white' else 'black'}")
    if to in ("fade", "white"):
        F.append(f"fade=t=out:st={L - ho:.4f}:d={ho:.4f}:color={'white' if to == 'white' else 'black'}")
    if F:
        lines.append(f"[{cur}]{','.join(F)}[fxf{i}]"); cur = f"fxf{i}"
    return lines, cur



def ffmpeg_error(stderr):
    """យកតែបន្ទាត់ error ដែលសំខាន់ (ដកបន្ទាត់ទូទៅ "Could not open encoder…" ចេញ)"""
    skip = ("could not open encoder before eof", "task finished with error", "terminating thread",
            "nothing was written into output", "conversion failed")
    lines = [l.strip() for l in (stderr or "").splitlines() if l.strip()]
    keep = [l for l in lines if not any(k in l.lower() for k in skip)]
    msg = " | ".join((keep or lines)[:4])
    return msg[:600] or "ffmpeg error"


_INFO = {}


def _info_cached(path):
    if path not in _INFO:
        _INFO[path] = video_info(path)
    return _INFO[path]


def _clip_parts(i, c, clips, sources, W, H, fps, color_chain, vin, ain, has_aud, any_audio):
    """filter សម្រាប់ដុំ video មួយ៖ កាត់ → ល្បឿន → ទំហំ → ពណ៌ → effect/transition → [vc{i}] [ac{i}]"""
    sp = max(0.05, float(c.get("speed", 1) or 1))
    a, b = float(c["in"]), float(c["out"])
    fit = f"scale={W}:{H}:force_original_aspect_ratio=decrease:force_divisible_by=2:flags=bicubic,setsar=1"
    color = f"{c.get('chain', color_chain) or 'null'},format=yuv420p"
    try:
        si = _info_cached(sources[c["sid"]])
        small = si["w"] * si["h"] < W * H          # video តូចជាង output → កែពណ៌មុនពង្រីក (លឿនជាង)
    except Exception:  # noqa: BLE001
        small = False
    body = (f"scale=out_range=tv,format=yuv420p,{color},{fit}" if small
            else f"{fit},scale=out_range=tv,format=yuv420p,{color}")
    fc = [f"[{vin}]trim=start={a:.3f}:end={b:.3f},setpts=(PTS-STARTPTS)/{sp:.5f},"
          f"{pre_filter(sources[c['sid']])}fps={fps},{body},"     # ពណ៌លើ video នីមួយៗ → ផ្ទៃខ្មៅ (letterbox) នៅខ្មៅ
          f"pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:black[vp{i}]"]
    fl, lab = clip_fx_graph(i, clips, W, H, fps, f"vp{i}")
    fc += fl
    L = clip_duration(c)                 # ប្រវែងពិតប្រាកដ (frame ចុងក្រោយពង្រីកបើខ្វះ) → transition ត្រូវពេល
    fc.append(f"[{lab}]tpad=stop_mode=clone:stop_duration=0.5,trim=duration={L:.4f},setpts=PTS-STARTPTS,settb=AVTB[vc{i}]")
    if any_audio:
        if has_aud:
            fc.append(f"[{ain}]atrim=start={a:.3f}:end={b:.3f},asetpts=PTS-STARTPTS,{_atempo(sp)},"
                      f"aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
                      f"apad,atrim=duration={L:.4f}[ac{i}]")
        else:                  # video គ្មានសំឡេង → ដាក់ស្ងាត់
            fc.append(f"anullsrc=r=48000:cl=stereo,atrim=0:{clip_duration(c):.3f},"
                      f"aformat=sample_fmts=fltp:channel_layouts=stereo[ac{i}]")
    return fc


def _overlay_parts(cur, idx, fps, W, H, jobs, text_dir, t0, has_text):
    """blur/mosaic និងអក្សរ/sticker ពីលើ video ដែលតភ្ជាប់រួច"""
    inputs, fc = [], []
    for n, j in enumerate(jobs):
        s0, s1 = float(j["start"]), float(j["end"])
        inputs += ["-framerate", f"{fps}", "-i", os.path.join(j["dir"], "m_%05d.png")]
        fc += [f"[{cur}]split=2[ba{n}][bs{n}]",
               f"[bs{n}]trim=start={s0:.3f}:end={s1:.3f},setpts=PTS-STARTPTS,"
               f"{_blur_filter(j.get('mode'), j.get('strength'), W, H)},format=yuv444p[fx{n}]",
               f"[{idx}:v]scale={W}:{H},format=gray[m{n}]",
               f"[fx{n}][m{n}]alphamerge,setpts=PTS+{s0:.3f}/TB[ov{n}]",
               f"[ba{n}][ov{n}]overlay=0:0:eof_action=pass:format=auto[b{n}]"]
        cur, idx = f"b{n}", idx + 1
    if has_text:
        inputs += ["-framerate", f"{fps}", "-i", os.path.join(text_dir, "f_%05d.png")]
        fc += [f"[{idx}:v]scale={W}:{H},format=rgba,setpts=PTS+{t0:.3f}/TB[t]",
               f"[{cur}][t]overlay=0:0:eof_action=pass:format=auto[ct]"]
        cur = "ct"
    fc.append(f"[{cur}]format=yuv420p[v]" if (jobs or has_text) else f"[{cur}]null[v]")
    return inputs, fc


_HW = {}


def hw_encoder():
    """រក encoder GPU (NVIDIA / Intel / AMD) — លឿនជាង CPU ច្រើនដង; None បើគ្មាន"""
    if "enc" in _HW:
        return _HW["enc"]
    _HW["enc"] = None
    try:
        names = _run(["ffmpeg", "-hide_banner", "-encoders"]).stdout
    except Exception:  # noqa: BLE001
        return None
    for enc in ("h264_nvenc", "h264_qsv", "h264_amf"):
        if enc not in names:
            continue
        r = _run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "color=black:s=1280x720:r=30:d=0.5",
                  "-pix_fmt", "yuv420p", "-c:v", enc, "-f", "null", "-"], timeout=30)
        if r.returncode == 0:
            _HW["enc"] = enc
            break
    print(f"video encoder: {_HW['enc'] or 'libx264 (CPU)'}")
    return _HW["enc"]


def _venc(crf, hw):
    q = str(int(crf) + 3)
    if hw == "h264_nvenc":
        return ["-c:v", hw, "-preset", "p4", "-rc", "vbr", "-cq", q, "-b:v", "0", "-maxrate", "80M", "-bufsize", "160M"]
    if hw == "h264_qsv":
        return ["-c:v", hw, "-preset", "faster", "-global_quality", q]
    if hw == "h264_amf":
        return ["-c:v", hw, "-quality", "speed", "-rc", "cqp", "-qp_i", q, "-qp_p", q, "-qp_b", q]
    return ["-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf)]


def _enc_args(W, H, fps, crf, any_audio, out_path, amap="[acat]", hw=None):
    big = W * H > 2560 * 1440
    return [*(["-map", amap, "-c:a", "aac", "-b:a", "192k"] if any_audio else []),
            *_venc(crf, hw), "-r", f"{fps}", "-pix_fmt", "yuv420p",
            *(["-level:v", "5.2"] if (big or fps > 30) and not hw else []),
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
            "-movflags", "+faststart", out_path]


def _run_enc(base, W, H, fps, crf, any_audio, out_path):
    """export ដោយ GPU (បើមាន) — បរាជ័យ → CPU (libx264)"""
    hw = hw_encoder()
    if hw:
        t = time.time()
        r = _run(base + _enc_args(W, H, fps, crf, any_audio, out_path, hw=hw))
        if r.returncode == 0:
            print(f"export with {hw}: {time.time() - t:.1f}s")
            return r
        print(f"{hw} failed, using CPU: {ffmpeg_error(r.stderr)}")
        _HW["enc"] = None
    t = time.time()
    r = _run(base + _enc_args(W, H, fps, crf, any_audio, out_path))
    print(f"export with libx264: {time.time() - t:.1f}s")
    return r


def export_project(sources, clips, W, H, fps, color_chain, text_dir, t0, out_path, blur_jobs=None,
                   crf=18, progress=None):
    """Export project៖ video ច្រើន → កាត់/ល្បឿន/ទំហំ/fps ដូចគ្នា → តភ្ជាប់ → blur → អក្សរ
    វិធីទី ១៖ graph តែមួយ (លឿន) — បើ ffmpeg មិនព្រម → វិធីទី ២៖ export ដុំម្តងមួយៗ ហើយតភ្ជាប់"""
    has_text = bool(text_dir) and bool(glob.glob(os.path.join(text_dir, "f_*.png")))
    jobs = [j for j in (blur_jobs or []) if glob.glob(os.path.join(j["dir"], "m_*.png"))]
    order = list(dict.fromkeys(c["sid"] for c in clips))
    aud = {sid: has_audio(sources[sid]) for sid in order}
    any_audio = any(aud.values())
    try:
        _export_single(sources, clips, W, H, fps, color_chain, text_dir, t0, out_path, jobs, crf,
                       order, aud, any_audio, has_text)
        return out_path
    except RuntimeError as e:
        print(f"export (one graph) failed -> trying clip by clip: {e}")
    _export_segments(sources, clips, W, H, fps, color_chain, text_dir, t0, out_path, jobs, crf,
                     aud, any_audio, has_text, progress)
    return out_path


def _export_single(sources, clips, W, H, fps, color_chain, text_dir, t0, out_path, jobs, crf,
                   order, aud, any_audio, has_text):
    inputs, idx_of = [], {}
    for sid in order:
        idx_of[sid] = len(inputs) // 2
        inputs += ["-i", sources[sid]]
    uses = {sid: [i for i, c in enumerate(clips) if c["sid"] == sid] for sid in order}
    fc = []
    for sid in order:          # video ដើមនីមួយៗ អាចប្រើច្រើនដង (duplicate / កាត់)
        k, n = idx_of[sid], len(uses[sid])
        fc.append(f"[{k}:v]split={n}" + "".join(f"[v{k}_{i}]" for i in uses[sid]) if n > 1 else f"[{k}:v]null[v{k}_{uses[sid][0]}]")
        if aud[sid] and any_audio:
            fc.append(f"[{k}:a]asplit={n}" + "".join(f"[a{k}_{i}]" for i in uses[sid]) if n > 1 else f"[{k}:a]anull[a{k}_{uses[sid][0]}]")
    for i, c in enumerate(clips):
        k = idx_of[c["sid"]]
        fc += _clip_parts(i, c, clips, sources, W, H, fps, color_chain, f"v{k}_{i}", f"a{k}_{i}", aud[c["sid"]], any_audio)
    jf, cv, ca, _ = join_graph(len(clips), W, H, fps, clips, any_audio, lambda i: f"vc{i}", lambda i: f"ac{i}")
    fc += jf
    fc.append(f"[{cv}]format=yuv444p[c0]" if (jobs or has_text) else f"[{cv}]null[c0]")
    if any_audio:
        fc.append(f"[{ca}]anull[acat]")
    oi, of = _overlay_parts("c0", len(order), fps, W, H, jobs, text_dir, t0, has_text)
    base = ["ffmpeg", "-y", "-loglevel", "error", *inputs, *oi, "-filter_complex", ";".join(fc + of), "-map", "[v]"]
    r = _run_enc(base, W, H, fps, crf, any_audio, out_path)
    if r.returncode != 0:
        print("ffmpeg stderr (one graph):\n" + (r.stderr or "")[-4000:])
        raise RuntimeError(ffmpeg_error(r.stderr))


def _export_segments(sources, clips, W, H, fps, color_chain, text_dir, t0, out_path, jobs, crf,
                     aud, any_audio, has_text, progress=None):
    tmp = tempfile.mkdtemp(dir=WORK, prefix="seg_")
    try:
        segs = []
        for i, c in enumerate(clips):
            seg = os.path.join(tmp, f"s_{i:03d}.mkv")
            fc = _clip_parts(i, c, clips, sources, W, H, fps, color_chain, "0:v", "0:a", aud[c["sid"]], any_audio)
            cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", sources[c["sid"]], "-filter_complex", ";".join(fc),
                   "-map", f"[vc{i}]", *(["-map", f"[ac{i}]", "-c:a", "pcm_s16le"] if any_audio else []),
                   "-c:v", "libx264", "-preset", "ultrafast", "-crf", "8", "-pix_fmt", "yuv420p", "-r", f"{fps}", seg]
            r = _run(cmd)
            if r.returncode != 0:
                print(f"ffmpeg stderr (clip {i + 1}):\n" + (r.stderr or "")[-4000:])
                raise RuntimeError(f"ដុំ video ទី {i + 1} ({os.path.basename(sources[c['sid']])}): {ffmpeg_error(r.stderr)}")
            segs.append(seg)
            if progress:
                progress((i + 1) / (len(clips) + 1))
        ins = []
        for sg in segs:
            ins += ["-i", sg]
        fc = []
        for i in range(len(segs)):
            fc.append(f"[{i}:v]setpts=PTS-STARTPTS,settb=AVTB[sv{i}]")
            if any_audio:
                fc.append(f"[{i}:a]asetpts=PTS-STARTPTS[sa{i}]")
        jf, cv, ca, _ = join_graph(len(segs), W, H, fps, clips, any_audio, lambda i: f"sv{i}", lambda i: f"sa{i}")
        fc += jf + [f"[{cv}]format=yuv444p[c0]" if (jobs or has_text) else f"[{cv}]null[c0]"] + ([f"[{ca}]anull[acat]"] if any_audio else [])
        oi, of = _overlay_parts("c0", len(segs), fps, W, H, jobs, text_dir, t0, has_text)
        base = ["ffmpeg", "-y", "-loglevel", "error", *ins, *oi, "-filter_complex", ";".join(fc + of), "-map", "[v]"]
        r = _run_enc(base, W, H, fps, crf, any_audio, out_path)
        if r.returncode != 0:
            print("ffmpeg stderr (join):\n" + (r.stderr or "")[-4000:])
            raise RuntimeError(ffmpeg_error(r.stderr))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
