"""
AI Video Grader — កែ color tone របស់ video ដោយគ្រាន់តែចុចជ្រើស
ដំណើរការ៖  python app.py   រួចបើក http://127.0.0.1:7860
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
    import gradio as gr
    import grader
except Exception as e:  # noqa: BLE001
    show_error(f"មិនអាចបើក app បានទេ — សូមដំណើរការ install.bat ម្តងទៀត\n\n{e}")
    sys.exit(1)

import inspect
import json

STATE = {}  # រក្សា filter ចុងក្រោយ
SETTINGS = os.path.join(HERE, "settings.json")

PRESET_ICONS = {
    "Cinematic": "🎬", "Teal & Orange": "🌅", "Vintage Film": "📼",
    "Bright & Clean": "☀️", "Moody Dark": "🌙", "Warm Golden Hour": "🌇",
    "Black & White": "🖤",
}


def load_key():
    try:
        with open(SETTINGS, encoding="utf-8") as f:
            return json.load(f).get("api_key", "")
    except (OSError, ValueError):
        return os.environ.get("ANTHROPIC_API_KEY", "")


def save_key(key):
    try:
        with open(SETTINGS, "w", encoding="utf-8") as f:
            json.dump({"api_key": key.strip()}, f)
    except OSError:
        pass


def preview(video, preset, intensity, note, api_key, progress=gr.Progress()):
    if not video:
        raise gr.Error("សូមបញ្ចូល video ជាមុនសិន")
    if not api_key.strip():
        raise gr.Error("សូមបញ្ចូល Claude API key ក្នុង ⚙️ ការកំណត់")
    save_key(api_key)
    progress(0.1, desc="កំពុងចាប់យករូបភាពពី video…")
    frames = grader.extract_frames(video)
    progress(0.4, desc="Claude កំពុងវិភាគពណ៌…")
    chain, explanation = grader.ask_claude(frames, preset, intensity, note, api_key.strip())
    progress(0.9, desc="កំពុងបង្កើត preview…")
    STATE["chain"] = chain
    after = grader.apply_to_image(frames[1], chain)
    return (frames[1], after), f"💡 {explanation}", chain, gr.update(interactive=True)


def export(video, chain, progress=gr.Progress()):
    if not video:
        raise gr.Error("សូមបញ្ចូល video ជាមុនសិន")
    chain = grader.validate_filter(chain or STATE.get("chain", ""))
    progress(0.2, desc="កំពុង export video… (អាចយូរបន្តិចសម្រាប់ video វែង)")
    out = os.path.join(os.path.expanduser("~"), "Videos" if os.name == "nt" else "Movies")
    os.makedirs(out, exist_ok=True)
    out_path = os.path.join(out, f"graded_{int(time.time())}.mp4")
    grader.apply_to_video(video, chain, out_path)
    gr.Info(f"✅ រក្សាទុករួច៖ {out_path}")
    return out_path


THEME = gr.themes.Soft(
    primary_hue="teal", secondary_hue="orange", neutral_hue="slate",
    radius_size="lg",
    font=[gr.themes.GoogleFont("Inter"), gr.themes.GoogleFont("Kantumruy Pro"), "sans-serif"],
).set(
    body_background_fill_dark="#0b0f17",
    block_background_fill_dark="#121826",
    block_border_color_dark="#1f2937",
    input_background_fill_dark="#0f1522",
    button_primary_background_fill="linear-gradient(90deg, #14b8a6, #f59e0b)",
    button_primary_background_fill_dark="linear-gradient(90deg, #14b8a6, #f59e0b)",
    button_primary_background_fill_hover_dark="linear-gradient(90deg, #2dd4bf, #fbbf24)",
    button_primary_text_color_dark="#0b0f17",
    slider_color_dark="#14b8a6",
)

CSS = """
.gradio-container { max-width: 1400px !important; margin: 0 auto !important; }
footer { display: none !important; }
#header { display:flex; align-items:center; gap:14px; padding:18px 4px 6px; }
#header .logo { width:46px; height:46px; border-radius:14px; display:grid; place-items:center;
  font-size:24px; background:linear-gradient(135deg,#14b8a6,#f59e0b); }
#header h1 { margin:0; font-size:24px; font-weight:700; letter-spacing:-0.3px; }
#header .sub { opacity:.6; font-size:13px; margin-top:2px; }
#header .ver { margin-left:auto; font-size:12px; padding:4px 10px; border-radius:999px;
  border:1px solid rgba(20,184,166,.4); color:#5eead4; }
.panel { border:1px solid #1f2937 !important; border-radius:18px !important; padding:6px !important; }
.step { font-weight:600; font-size:13px; opacity:.85; margin:6px 0 -4px; }
.step b { display:inline-grid; place-items:center; width:22px; height:22px; border-radius:50%;
  background:#14b8a6; color:#0b0f17; margin-right:6px; font-size:12px; }
#preset .wrap { display:grid !important; grid-template-columns:repeat(2,1fr); gap:8px; }
#preset label { justify-content:flex-start; padding:12px 14px !important; border-radius:12px !important;
  border:1px solid #1f2937 !important; transition:all .15s ease; cursor:pointer; }
#preset label:hover { border-color:#14b8a6 !important; transform:translateY(-1px); }
#preset label.selected { border-color:#14b8a6 !important;
  background:linear-gradient(135deg,rgba(20,184,166,.18),rgba(245,158,11,.12)) !important; }
#preset input[type=radio] { display:none; }
.big-btn { height:52px !important; font-size:16px !important; font-weight:700 !important; }
#explain textarea { font-size:14px !important; }
"""

HEADER = f"""
<div id="header">
  <div class="logo">🎬</div>
  <div><h1>AI Video Grader</h1>
  <div class="sub">ជ្រើសស្ទីល ចុចមួយដង — Claude កែពណ៌ឲ្យ</div></div>
  <div class="ver">v{updater.local_version()}</div>
</div>
"""

# Gradio 6 ដាក់ theme/css ក្នុង launch(), Gradio 5 ដាក់ក្នុង Blocks()
_STYLE_IN_LAUNCH = "css" in inspect.signature(gr.Blocks.launch).parameters
_blocks_kw = {} if _STYLE_IN_LAUNCH else {"theme": THEME, "css": CSS}

with gr.Blocks(title="AI Video Grader", analytics_enabled=False, **_blocks_kw) as demo:
    gr.HTML(HEADER)
    with gr.Row(equal_height=False):
        with gr.Column(scale=4, elem_classes="panel"):
            gr.HTML('<div class="step"><b>1</b>ដាក់ video</div>')
            video = gr.Video(show_label=False, sources=["upload"], height=230)

            gr.HTML('<div class="step"><b>2</b>ជ្រើសស្ទីលពណ៌</div>')
            preset = gr.Radio([(f"{PRESET_ICONS.get(k, '🎨')}  {k}", k) for k in grader.PRESETS],
                              value="Cinematic", show_label=False, elem_id="preset")
            intensity = gr.Slider(0, 100, value=60, step=5, label="កម្រិតខ្លាំង")
            note = gr.Textbox(label="ចំណាំបន្ថែម (មិនចាំបាច់)", lines=1,
                              placeholder="ឧ. កុំឲ្យស្បែកមនុស្សលឿងពេក")

            _key = load_key()
            with gr.Accordion("⚙️ ការកំណត់", open=not _key):
                api_key = gr.Textbox(label="Claude API key", type="password", value=_key,
                                     info="រក្សាទុកតែលើកុំព្យូទ័រនេះប៉ុណ្ណោះ")

            btn_preview = gr.Button("✨ Preview", variant="primary", elem_classes="big-btn")

        with gr.Column(scale=6, elem_classes="panel"):
            gr.HTML('<div class="step"><b>3</b>ប្រៀបធៀប មុន ↔ ក្រោយ</div>')
            compare = gr.ImageSlider(show_label=False, height=420, interactive=False) \
                if hasattr(gr, "ImageSlider") else gr.Gallery(show_label=False, columns=2, height=420)
            explanation = gr.Markdown("ចុច **✨ Preview** ដើម្បីមើលលទ្ធផល", elem_id="explain")
            with gr.Accordion("🔧 កម្រិតខ្ពស់ (FFmpeg filter)", open=False):
                chain = gr.Textbox(show_label=False, lines=2)

            gr.HTML('<div class="step"><b>4</b>Export</div>')
            btn_export = gr.Button("💾 Export video", variant="primary",
                                   elem_classes="big-btn", interactive=False)
            result = gr.Video(label="លទ្ធផល", height=260)

    btn_preview.click(preview, [video, preset, intensity, note, api_key],
                      [compare, explanation, chain, btn_export])
    btn_export.click(export, [video, chain], result)


def main():
    if not grader.check_ffmpeg():
        show_error("រកមិនឃើញ FFmpeg ទេ — សូមដំណើរការ install.bat ម្តងទៀត")
        return
    launch_kw = {"theme": THEME, "css": CSS} if _STYLE_IN_LAUNCH else {}
    demo.launch(prevent_thread_lock=True, inbrowser=False, quiet=True, **launch_kw)
    url = demo.local_url.rstrip("/") + "/?__theme=dark"
    try:
        import webview  # pywebview: បើកក្នុងផ្ទាំង window ផ្ទាល់ខ្លួន
        webview.create_window("AI Video Grader", url, width=1360, height=880,
                              min_size=(1000, 680), background_color="#0b0f17")
        webview.start()
    except Exception as e:  # noqa: BLE001  — បើ window មិនដើរ ប្រើ browser ជំនួស
        print(f"webview failed: {e}")
        import webbrowser
        webbrowser.open(url)
        demo.block_thread()
    demo.close()
    os._exit(0)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001
        show_error(f"មាន error៖\n\n{e}\n\nសូមផ្ញើ file app.log ទៅ Claude")
        raise
