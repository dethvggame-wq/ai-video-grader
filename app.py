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

STATE = {}  # រក្សា filter ចុងក្រោយ


def preview(video, preset, intensity, note, api_key):
    if not video:
        raise gr.Error("សូមបញ្ចូល video ជាមុនសិន")
    if not (api_key or os.environ.get("ANTHROPIC_API_KEY")):
        raise gr.Error("សូមបញ្ចូល Claude API key")
    frames = grader.extract_frames(video)
    chain, explanation = grader.ask_claude(frames, preset, intensity, note, api_key or None)
    STATE["chain"] = chain
    before = frames[1]
    after = grader.apply_to_image(before, chain)
    return before, after, explanation, chain


def export(video, chain):
    if not video:
        raise gr.Error("សូមបញ្ចូល video ជាមុនសិន")
    chain = grader.validate_filter(chain or STATE.get("chain", ""))
    base, _ = os.path.splitext(video)
    out = os.path.join(os.path.expanduser("~"), "Videos" if os.name == "nt" else "Movies")
    os.makedirs(out, exist_ok=True)
    out_path = os.path.join(out, f"graded_{int(time.time())}.mp4")
    return grader.apply_to_video(video, chain, out_path)


with gr.Blocks(title="AI Video Grader", analytics_enabled=False) as demo:
    gr.Markdown(f"# 🎬 AI Video Grader <small>v{updater.local_version()}</small>\nជ្រើស video → ជ្រើសស្ទីល → ចុច Preview → ពេញចិត្តហើយចុច Export")
    with gr.Row():
        with gr.Column(scale=1):
            video = gr.Video(label="Video", sources=["upload"])
            preset = gr.Radio(list(grader.PRESETS), value="Cinematic", label="ស្ទីលពណ៌")
            intensity = gr.Slider(0, 100, value=60, step=5, label="កម្រិតខ្លាំង")
            note = gr.Textbox(label="ចំណាំបន្ថែម (មិនចាំបាច់)",
                              placeholder="ឧ. កុំឲ្យស្បែកមនុស្សលឿងពេក")
            api_key = gr.Textbox(label="Claude API key", type="password",
                                 value=os.environ.get("ANTHROPIC_API_KEY", ""))
            btn_preview = gr.Button("✨ Preview", variant="primary")
        with gr.Column(scale=2):
            with gr.Row():
                img_before = gr.Image(label="មុន")
                img_after = gr.Image(label="ក្រោយ")
            explanation = gr.Textbox(label="Claude ពន្យល់", interactive=False)
            chain = gr.Textbox(label="FFmpeg filter (កែដោយដៃបាន)")
            btn_export = gr.Button("💾 Export video", variant="primary")
            result = gr.Video(label="លទ្ធផល")

    btn_preview.click(preview, [video, preset, intensity, note, api_key],
                      [img_before, img_after, explanation, chain])
    btn_export.click(export, [video, chain], result)

def main():
    if not grader.check_ffmpeg():
        show_error("រកមិនឃើញ FFmpeg ទេ — សូមដំណើរការ install.bat ម្តងទៀត")
        return
    demo.launch(prevent_thread_lock=True, inbrowser=False, quiet=True)
    url = demo.local_url
    try:
        import webview  # pywebview: បើកក្នុងផ្ទាំង window ផ្ទាល់ខ្លួន
        webview.create_window("AI Video Grader", url, width=1280, height=820,
                              min_size=(900, 600))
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
