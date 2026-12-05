import time
import spaces
import gradio as gr

from main import app as fastapi_app

@spaces.GPU(duration=5)
def warmup():
    return "FinSense runtime ready"

with gr.Blocks() as demo:
    gr.Markdown("## FinSense FastAPI Backend Active")
    btn = gr.Button("Check Runtime")
    out = gr.Textbox(label="Status")
    btn.click(fn=warmup, outputs=out)

demo.launch(
    server_name="0.0.0.0",
    server_port=7860,
    ssr_mode=False,
    prevent_thread_lock=True,
)
demo.app.mount("/api", fastapi_app)

while True:
    time.sleep(3600)
