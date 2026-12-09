"""
ផ្នែកស្នូល៖ ចាប់ frame ពី video, សួរ Claude, និងកែពណ៌ video ដោយ FFmpeg
"""
import base64
import json
import os
import re
import shutil
import subprocess
import tempfile

MODEL = "claude-sonnet-5-5"

# ---------- Preset ដែលអ្នកប្រើចុចជ្រើស (កែ ឬបន្ថែមបានតាមចិត្ត) ----------
PRESETS = {
    "Cinematic": "a cinematic film look: slightly lifted blacks, gentle contrast, soft desaturation, subtle warm highlights",
    "Teal & Orange": "the Hollywood teal-and-orange look: teal/cyan shadows, warm orange skin tones and highlights",
    "Vintage Film": "a vintage 1970s film look: faded blacks, warm yellow cast, reduced saturation, soft contrast",
    "Bright & Clean": "a bright, clean, airy look: higher exposure, clean whites, natural but vivid colors",
    "Moody Dark": "a moody dark look: deeper shadows, cool tones, low saturation, strong contrast",
    "Warm Golden Hour": "a warm golden-hour look: warm golden highlights, glowing skin, soft contrast",
    "Black & White": "a rich black-and-white look with good contrast and deep blacks",
}

# FFmpeg filter ដែលអនុញ្ញាតឲ្យ Claude ប្រើ (ការពារកុំឲ្យដំណើរការ filter ផ្សេងៗ)
ALLOWED_FILTERS = {"eq", "colorbalance", "curves", "hue", "colortemperature",
                   "vibrance", "colorchannelmixer", "unsharp", "vignette", "noise"}

SYSTEM_PROMPT = """You are an expert video colorist. You receive frames from a video and a target look.
Return ONLY a JSON object, no other text, in this exact form:
{"filter": "<ffmpeg -vf filter chain>", "explanation": "<one short sentence>"}

Rules for the filter chain:
- Use ONLY these FFmpeg filters: eq, colorbalance, curves, hue, colortemperature, vibrance, colorchannelmixer, unsharp, vignette, noise
- Separate filters with commas. No input/output labels, no file names, no quotes inside.
- Base your values on what you see in the frames (exposure, white balance, skin tones), so the result looks natural and well balanced.
- Scale the strength of the look by the requested intensity (0-100)."""


def check_ffmpeg():
    return shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


def get_duration(video_path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", video_path],
        capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


def extract_frames(video_path, count=3, width=768):
    """ចាប់ frame ពីកន្លែងផ្សេងៗក្នុង video (បង្រួមទំហំ ដើម្បីសន្សំថ្លៃ API)"""
    duration = get_duration(video_path)
    tmpdir = tempfile.mkdtemp(prefix="frames_")
    paths = []
    for i in range(count):
        t = duration * (i + 1) / (count + 1)
        p = os.path.join(tmpdir, f"frame_{i}.jpg")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t:.2f}",
                        "-i", video_path, "-frames:v", "1",
                        "-vf", f"scale={width}:-2", "-q:v", "3", p], check=True)
        paths.append(p)
    return paths


def validate_filter(chain):
    """ពិនិត្យថា filter ពី Claude មានសុវត្ថិភាព"""
    chain = chain.strip()
    if not chain or len(chain) > 1000:
        raise ValueError("Filter ទទេ ឬវែងពេក")
    if re.search(r"[\[\];'\"`$|&<>]", chain):
        raise ValueError(f"Filter មានតួអក្សរមិនអនុញ្ញាត: {chain}")
    for part in chain.split(","):
        name = part.split("=", 1)[0].strip()
        if name not in ALLOWED_FILTERS:
            raise ValueError(f"Filter '{name}' មិនត្រូវបានអនុញ្ញាត")
    return chain


def ask_claude(frame_paths, preset, intensity, extra_note="", api_key=None):
    """ផ្គុំ prompt ដោយស្វ័យប្រវត្តិ ហើយសួរ Claude"""
    import anthropic
    client = anthropic.Anthropic(api_key=api_key or os.environ.get("ANTHROPIC_API_KEY"))

    content = []
    for p in frame_paths:
        with open(p, "rb") as f:
            data = base64.standard_b64encode(f.read()).decode()
        content.append({"type": "image",
                        "source": {"type": "base64", "media_type": "image/jpeg", "data": data}})
    text = f"Target look: {PRESETS[preset]}\nIntensity: {intensity}/100"
    if extra_note.strip():
        text += f"\nExtra request from the user: {extra_note.strip()}"
    content.append({"type": "text", "text": text})

    msg = client.messages.create(model=MODEL, max_tokens=800, system=SYSTEM_PROMPT,
                                 messages=[{"role": "user", "content": content}])
    return parse_response(msg.content[0].text)


def parse_response(raw):
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if not match:
        raise ValueError(f"Claude មិនបានឆ្លើយជា JSON: {raw[:200]}")
    data = json.loads(match.group(0))
    return validate_filter(data["filter"]), data.get("explanation", "")


def apply_to_image(image_path, chain):
    out = image_path.replace(".jpg", "_graded.jpg")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", image_path,
                    "-vf", chain, "-q:v", "3", out], check=True)
    return out


def apply_to_video(video_path, chain, out_path):
    """Export video ពេញ (រក្សាសំឡេងដើម)"""
    result = subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", video_path, "-vf", chain,
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
         "-c:a", "copy", out_path], capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(result.stderr[-500:])
    return out_path
