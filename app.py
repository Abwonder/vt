import gradio_app

# Hugging Face Spaces expects a standard app entrypoint.
# This wrapper imports the existing Gradio interface and exposes it.

if __name__ == "__main__":
    gradio_app.demo.launch()
