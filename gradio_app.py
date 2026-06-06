import os
import tempfile
import shutil
import zipfile
import io
import time
import logging
from typing import List

import gradio as gr
import pandas as pd
from vtgodmode.excel_processor import ExcelPreprocessor
from vtgodmode.hash_processor import HashProcessor
from vtgodmode.complete_processor import CompleteProcessor
from vtgodmode.config import load_config

logger = logging.getLogger("vtgodmode_gradio")
logger.setLevel(logging.INFO)

config = load_config()
if "VT_API_KEY" in os.environ:
    vt_keys = [os.environ.get("VT_API_KEY")]
else:
    vt_keys = config.get("api_keys", [])


def save_uploaded_files(uploaded_files, dest_dir: str) -> List[str]:
    paths = []
    for uploaded in uploaded_files:
        target = os.path.join(dest_dir, uploaded.name)
        with open(target, "wb") as f:
            f.write(uploaded.read())
        paths.append(target)
    return paths


def zip_folder(folder_path: str) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for root, _, files in os.walk(folder_path):
            for file in files:
                full = os.path.join(root, file)
                arcname = os.path.relpath(full, folder_path)
                z.write(full, arcname)
    buf.seek(0)
    return buf.read()


def process_files(files, run_hash: bool):
    tmp_root = tempfile.mkdtemp(prefix="vtgodmode_")
    raw_dir = os.path.join(tmp_root, "raw")
    processed_dir = os.path.join(tmp_root, "processed_inputs")
    complete_dir = os.path.join(tmp_root, "complete_files")
    os.makedirs(raw_dir, exist_ok=True)
    os.makedirs(processed_dir, exist_ok=True)
    os.makedirs(complete_dir, exist_ok=True)

    saved_paths = save_uploaded_files(files, raw_dir)

    pre = ExcelPreprocessor(output_dir=processed_dir, use_gui=False)
    pre.process_files(saved_paths)

    if run_hash and vt_keys:
        hash_proc = HashProcessor(api_keys=vt_keys, processed_dir=processed_dir, logger=logger)
        hash_proc.process_all_hash_files()

    complete_proc = CompleteProcessor(processed_dir=processed_dir, output_dir=complete_dir, logger=logger)
    complete_proc.process_all()

    zip_bytes = zip_folder(complete_dir)
    shutil.rmtree(tmp_root)
    return ("vtgodmode_results.zip", zip_bytes)


demo = gr.Interface(
    fn=process_files,
    inputs=[gr.File(file_count="multiple", label="Upload Excel files"), gr.Checkbox(label="Run VirusTotal enrichment", value=bool(vt_keys))],
    outputs=[gr.Textbox(label="Result filename"), gr.File(label="Download ZIP")],
    title="VirusTotalGodMode (Gradio)",
    description="Upload Excel files and run the pipeline. Provide VT API key in Secrets.",
)

if __name__ == "__main__":
    demo.launch()
