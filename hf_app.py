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

# Launch Gradio on 7860 and mount FastAPI routes at /api
app = demo.launch(
    server_name="0.0.0.0",
    server_port=7860,
    prevent_thread_lock=True,
)
demo.app.mount("/api", fastapi_app)

# Keep the process alive
import time
while True:
    time.sleep(3600)
