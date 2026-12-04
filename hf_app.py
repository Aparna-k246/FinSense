import spaces
import gradio as gr
from main import app as fastapi_app

@spaces.GPU
def warmup():
    return "FinSense runtime ready"

with gr.Blocks() as demo:
    gr.Markdown("## FinSense FastAPI Backend Active")
    btn = gr.Button("Check Runtime")
    out = gr.Textbox(label="Status")
    btn.click(fn=warmup, outputs=out)

demo.app.include_router(fastapi_app.router)

if __name__ == "__main__":
    demo.launch(server_name="0.0.0.0", server_port=7860)
