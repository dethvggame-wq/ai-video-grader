"""
Font៖ ទាញយកពី Google Fonts ម្តង (ត្រូវការ internet លើកដំបូង) រួចរក្សាទុកក្នុង folder fonts/
ពេលក្រោយប្រើបាន offline
"""
import json
import os
import re
import threading
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "fonts")
CATALOG = os.path.join(HERE, "presets", "fonts.json")
_LOCK = threading.Lock()


def catalog():
    try:
        with open(CATALOG, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        data = {"khmer": ["Kantumruy Pro"], "english": ["Inter"]}
    out = [{"family": display(n), "script": "km"} for n in data.get("khmer", [])]
    out += [{"family": display(n), "script": "en"} for n in data.get("english", [])]
    for fam in out:
        base, w, _ = resolve(fam["family"])
        fam["cached"] = os.path.exists(_path(base, w))
    return out


# "Kantumruy Pro@300" → font ក្រាស់/ស្តើងផ្សេងៗ បង្ហាញជា "Kantumruy Pro Light"
WEIGHT_NAMES = {100: "Thin", 200: "ExtraLight", 300: "Light", 500: "Medium", 600: "SemiBold", 800: "ExtraBold", 900: "Black"}
_BY_NAME = {f"{n}": w for w, n in WEIGHT_NAMES.items()}


def display(entry):
    if "@" in entry:
        base, w = entry.rsplit("@", 1)
        return f"{base} {WEIGHT_NAMES.get(int(w), w)}"
    return entry


def resolve(family):
    """ឈ្មោះបង្ហាញ → (family ពិត, weight ធម្មតា, weight ដិត)"""
    try:
        with open(CATALOG, encoding="utf-8") as f:
            data = json.load(f)
        if family in data.get("khmer", []) + data.get("english", []):   # ឈ្មោះពិត ដូចជា "Archivo Black"
            return family, 400, 700
    except (OSError, ValueError):
        pass
    parts = family.rsplit(" ", 1)
    if len(parts) == 2 and parts[1] in _BY_NAME:
        w = _BY_NAME[parts[1]]
        return parts[0], w, (w if w >= 700 else 700)
    return family, 400, 700


def _path(family, weight):
    safe = re.sub(r"[^A-Za-z0-9]+", "_", family)
    return os.path.join(CACHE, f"{safe}-{weight}.ttf")


def _download(family, weight):
    """ទាញ TTF មួយ weight; ត្រឡប់ path ឬ None"""
    dst = _path(family, weight)
    if os.path.exists(dst):
        return dst
    fam = urllib.parse.quote(family).replace("%20", "+")
    url = f"https://fonts.googleapis.com/css2?family={fam}" + ("" if weight == 400 else f":wght@{weight}")
    # User-Agent ធម្មតា → Google ឲ្យ file .ttf (មិនមែន woff2)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/4.0"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            css = r.read().decode("utf-8", "ignore")
    except Exception:  # noqa: BLE001 — family មិនមាន weight នេះ ឬគ្មាន internet
        return None
    urls = re.findall(r"url\((https://fonts\.gstatic\.com/[^)]+)\)", css)
    if not urls:
        return None
    os.makedirs(CACHE, exist_ok=True)
    tmp = dst + ".part"
    with urllib.request.urlopen(urls[0], timeout=30) as r, open(tmp, "wb") as f:
        f.write(r.read())
    os.replace(tmp, dst)
    return dst


def get(family):
    """ត្រឡប់ {"400": path|None, "700": path|None}"""
    base, wr, wb = resolve(family)
    with _LOCK:
        regular = _download(base, wr)
        bold = (regular if wb == wr else _download(base, wb)) if regular else None
    return {"400": regular, "700": bold}


def prefetch_all():
    """ទាញ font ទាំងអស់នៅ background (ដើម្បីប្រើ offline ពេលក្រោយ)"""
    def run():
        for fam in catalog():
            try:
                get(fam["family"])
            except Exception as e:  # noqa: BLE001
                print(f"font {fam['family']}: {e}")
    threading.Thread(target=run, daemon=True).start()
