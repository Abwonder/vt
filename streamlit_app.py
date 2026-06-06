import os
import tempfile
import shutil
import zipfile
import io
import time
import logging
from typing import List

import streamlit as st
import pandas as pd
from vtgodmode.excel_processor import ExcelPreprocessor
from vtgodmode.hash_processor import HashProcessor
from vtgodmode.complete_processor import CompleteProcessor
from vtgodmode.config import load_config


def save_uploaded_files(uploaded_files, dest_dir: str) -> List[str]:
    paths = []
    for uploaded in uploaded_files:
        target = os.path.join(dest_dir, uploaded.name)
        with open(target, "wb") as f:
            f.write(uploaded.getbuffer())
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


st.set_page_config(page_title="VirusTotalGodMode", layout="wide")
st.title("VirusTotalGodMode — Excel processing & VirusTotal enrichment")

config = load_config()
logger = logging.getLogger("vtgodmode_streamlit")
logger.setLevel(logging.INFO)

if "VT_API_KEY" in os.environ:
    vt_keys = [os.environ.get("VT_API_KEY")]
else:
    vt_keys = config.get("api_keys", [])

st.sidebar.header("Settings")
with st.sidebar.expander("Advanced"):
    show_hash = st.checkbox("Run VirusTotal hash enrichment", value=bool(vt_keys))
    keep_temp = st.checkbox("Keep temp files on server (for debugging)", value=False)

uploaded = st.file_uploader("Upload one or more Excel files", accept_multiple_files=True, type=["xlsx","xls"]) 

if st.button("Process"):
    if not uploaded:
        st.warning("Please upload at least one Excel file.")
    else:
        tmp_root = tempfile.mkdtemp(prefix="vtgodmode_")
        raw_dir = os.path.join(tmp_root, "raw")
        processed_dir = os.path.join(tmp_root, "processed_inputs")
        complete_dir = os.path.join(tmp_root, "complete_files")
        os.makedirs(raw_dir, exist_ok=True)
        os.makedirs(processed_dir, exist_ok=True)
        os.makedirs(complete_dir, exist_ok=True)

        st.info("Saving uploaded files...")
        saved_paths = save_uploaded_files(uploaded, raw_dir)
        st.success(f"Saved {len(saved_paths)} files to temporary folder.")

        # show working folder
        st.info(f"Working folder: {tmp_root}")

        # Ingest (split indicators)
        st.info("Running ingest stage...")
        pre = ExcelPreprocessor(output_dir=processed_dir, use_gui=False)
        processed = pre.process_files(saved_paths)
        st.success(f"Ingest produced {len(processed)} processed files in {processed_dir}.")

        # Hash enrichment
        if show_hash:
            if not vt_keys:
                st.warning("No VirusTotal API key configured; skipping hash enrichment.")
            else:
                hash_proc = HashProcessor(api_keys=vt_keys, processed_dir=processed_dir, logger=logger)
                total_hashes = hash_proc.count_hashes()
                st.info(f"Running VirusTotal enrichment (may take time)... total hashes: {total_hashes}")

                progress_bar = st.progress(0)
                status_txt = st.empty()
                eta_txt = st.empty()
                start_time = time.time()

                def progress_cb(processed_count: int, total_count: int):
                    # update progress and ETA
                    try:
                        pct = int(processed_count / total_count * 100) if total_count else 100
                    except Exception:
                        pct = 0
                    progress_bar.progress(min(100, pct))
                    elapsed = time.time() - start_time
                    avg = elapsed / processed_count if processed_count else 0
                    remaining = max(0, total_count - processed_count)
                    eta_seconds = int(avg * remaining)
                    eta_h = eta_seconds // 3600
                    eta_m = (eta_seconds % 3600) // 60
                    eta_s = eta_seconds % 60
                    eta_txt.info(f"ETA: {eta_h:02d}:{eta_m:02d}:{eta_s:02d} ({remaining} hashes remaining)")
                    status_txt.info(f"Processed {processed_count}/{total_count} hashes")

                hash_proc = HashProcessor(api_keys=vt_keys, processed_dir=processed_dir, logger=logger, progress_callback=progress_cb)
                # if no hashes just call process_all to be safe
                if total_hashes == 0:
                    st.info("No hashes found to enrich.")
                else:
                    hash_proc.total_hashes = total_hashes
                    hash_proc.process_all_hash_files()
                st.success("Hash enrichment complete.")

        # Complete
        st.info("Generating complete summary workbooks...")
        complete_proc = CompleteProcessor(processed_dir=processed_dir, output_dir=complete_dir, logger=logger)
        complete_proc.process_all()
        st.success("Complete files generated.")

        # Zip results
        st.info("Preparing download...")
        zip_bytes = zip_folder(complete_dir)
        timestamp = int(time.time())
        filename = f"vtgodmode_results_{timestamp}.zip"
        st.download_button(label="Download results ZIP", data=zip_bytes, file_name=filename)

        if not keep_temp:
            try:
                shutil.rmtree(tmp_root)
            except Exception:
                pass
        else:
            st.info(f"Temporary files retained at {tmp_root}")
