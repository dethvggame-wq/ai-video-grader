"""
Auto-update៖ ពិនិត្យ GitHub ពេលបើក app បើមានកំណែថ្មី ទាញយក ហើយជំនួស file ដោយស្វ័យប្រវត្តិ
ការកំណត់នៅក្នុង update.json
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
# file ដែលមិនត្រូវជំនួសពេល update
KEEP = {"app.log", "update.json", "settings.json", "_backup", "my_presets", "fonts"}


def _config():
    with open(os.path.join(HERE, "update.json"), encoding="utf-8") as f:
        cfg = json.load(f)
    repo, branch = cfg.get("repo", ""), cfg.get("branch", "main")
    if not repo or "YOUR_GITHUB" in repo:
        return None
    return {
        "version_url": cfg.get("version_url") or
        f"https://raw.githubusercontent.com/{repo}/{branch}/VERSION",
        "zip_url": cfg.get("zip_url") or
        f"https://github.com/{repo}/archive/refs/heads/{branch}.zip",
    }


def local_version():
    try:
        with open(os.path.join(HERE, "VERSION"), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return "0.0.0"


def _v(s):
    return tuple(int(x) for x in s.strip().lstrip("v").split(".") if x.isdigit())


def _read(path):
    try:
        with open(path, "rb") as f:
            return f.read()
    except OSError:
        return None


def check_and_update():
    """ត្រឡប់ (updated: bool, new_version) — មិនដែលបោះ error ទេ"""
    try:
        cfg = _config()
        if not cfg:
            return False, None
        with urllib.request.urlopen(cfg["version_url"], timeout=6) as r:
            remote = r.read().decode().strip()
        if _v(remote) <= _v(local_version()):
            return False, None

        tmp = tempfile.mkdtemp(prefix="avg_update_")
        zpath = os.path.join(tmp, "update.zip")
        with urllib.request.urlopen(cfg["zip_url"], timeout=60) as r, open(zpath, "wb") as f:
            shutil.copyfileobj(r, f)
        with zipfile.ZipFile(zpath) as z:
            z.extractall(tmp)
        roots = [d for d in os.listdir(tmp) if os.path.isdir(os.path.join(tmp, d))]
        src = os.path.join(tmp, roots[0])
        if not os.path.exists(os.path.join(src, "app.py")):
            raise RuntimeError("update zip មិនត្រឹមត្រូវ")

        old_req = _read(os.path.join(HERE, "requirements.txt"))

        # backup កំណែចាស់ (សម្រាប់ត្រឡប់ក្រោយបើមានបញ្ហា)
        backup = os.path.join(HERE, "_backup")
        shutil.rmtree(backup, ignore_errors=True)
        os.makedirs(backup)
        for name in os.listdir(HERE):
            if name not in KEEP and os.path.isfile(os.path.join(HERE, name)):
                shutil.copy2(os.path.join(HERE, name), backup)

        for root, _dirs, files in os.walk(src):
            rel = os.path.relpath(root, src)
            top = rel.split(os.sep)[0]
            if rel != "." and (top in KEEP or top.startswith(".")):
                continue  # រំលង _backup, .git, .github ។ល។
            os.makedirs(os.path.join(HERE, rel), exist_ok=True)
            for fn in files:
                if fn in KEEP:
                    continue
                shutil.copy2(os.path.join(root, fn), os.path.join(HERE, rel, fn))
        shutil.rmtree(tmp, ignore_errors=True)

        if _read(os.path.join(HERE, "requirements.txt")) != old_req:
            py = sys.executable.replace("pythonw.exe", "python.exe")
            flags = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW
            subprocess.run([py, "-m", "pip", "install", "-q", "--disable-pip-version-check",
                            "-r", os.path.join(HERE, "requirements.txt")],
                           creationflags=flags, check=False)
        return True, remote
    except Exception as e:  # noqa: BLE001 — គ្មាន internet ក៏ app នៅតែបើកបាន
        print(f"update check failed: {e}")
        return False, None


def restart():
    subprocess.Popen([sys.executable, os.path.join(HERE, "app.py")], cwd=HERE)
    os._exit(0)
