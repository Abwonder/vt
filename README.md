# VirusTotalGodMode

A production-style pipeline for Excel-based indicator processing, VirusTotal hash enrichment, and completed workbook generation.

## Project structure

```
VirusTotalGodMode/
├── config.json
├── master.py
├── README.md
├── requirements.txt
├── requirements-dev.txt
├── pyproject.toml
├── excel_processor.py
├── hash_processor.py
├── complete_processor.py
├── processed_inputs/         # outputs from ingest stage
├── complete_files/           # outputs from completion stage
├── vtgodmode/                # package implementation
│   ├── __init__.py
│   ├── cli.py
│   ├── config.py
│   ├── excel_processor.py
│   ├── hash_processor.py
│   └── complete_processor.py
└── tests/
    ├── test_config.py
    └── test_complete_processor.py
```

## Setup

Install runtime dependencies:

```bash
python3 -m pip install -r requirements.txt
```

Install dev/test dependencies:

```bash
python3 -m pip install -r requirements-dev.txt
```

Optional editable package install:

```bash
python3 -m pip install -e .
```

After this, the package command `vtgodmode` becomes available.

## Configuration

The pipeline uses `config.json` for settings. Supported keys:

- `api_keys`: array of VirusTotal API keys
- `processed_dir`: directory for ingest outputs (default `processed_inputs`)
- `complete_dir`: directory for complete workbook outputs (default `complete_files`)
- `raw_dir`: optional default input folder for raw Excel files
- `log_file`: optional pipeline log path

Example:

```json
{
  "api_keys": ["YOUR_API_KEY_HERE"],
  "processed_dir": "processed_inputs",
  "complete_dir": "complete_files",
  "raw_dir": "raw_inputs",
  "log_file": "pipeline.log"
}
```

## How it works

There are three primary stages:

1. `ingest` — read raw Excel files and write split indicator workbooks into `processed_inputs/`
2. `hash` — enrich hash files in `processed_inputs/` using VirusTotal API
3. `complete` — generate final summary workbooks into `complete_files/`

### Stage details

- `excel_processor.py` / `ExcelPreprocessor`
  - selects files from a chosen folder
  - parses workbook sheets
  - writes one output workbook per indicator type, per sheet

- `hash_processor.py` / `HashProcessor`
  - reads hash workbooks in `processed_inputs/`
  - enriches each hash via VirusTotal
  - writes back the same file with `SHA-256`, `NAME`, `SIZE`, `REFERENCE`, and `error`

- `complete_processor.py` / `CompleteProcessor`
  - reads processed Excel files from `processed_inputs/`
  - creates new sheets: `hash`, `name`, `ext`, `size`
  - writes completed workbooks to `complete_files/`

## Running the pipeline

### Use the orchestrator

Run a single stage or the full pipeline with `master.py`.

#### Ingest stage

```bash
python3 master.py ingest --input-dir raw_inputs
```

If `raw_dir` is set in `config.json`, you can just run:

```bash
python3 master.py ingest
```

If no input directory is configured, the app opens a folder picker and then a file picker rooted at that folder. Pick the specific files you want to process.

#### Hash stage

```bash
python3 master.py hash
```

This finds `hash` workbooks in `processed_inputs/` and enriches them.

#### Complete stage

```bash
python3 master.py complete
```

This creates permanent summary reports in `complete_files/`.

#### Full pipeline

```bash
python3 master.py all --input-dir raw_inputs
```

or if `raw_dir` is configured:

```bash
python3 master.py all
```

### Use the package CLI

After `pip install -e .` the same commands are available as:

```bash
vtgodmode ingest --input-dir raw_inputs
vtgodmode hash
vtgodmode complete
vtgodmode all --input-dir raw_inputs
```

And to see help:

```bash
vtgodmode --help
```

### Direct script commands

You can also run individual scripts directly if needed:

```bash
python3 excel_processor.py
python3 hash_processor.py
python3 complete_processor.py
```

But `master.py` / `vtgodmode` is the recommended orchestrator.

## Where output files are written

- `processed_inputs/` — files created by ingest stage
- `complete_files/` — finalized summary workbooks

If you use `--output-dir` or config overrides, those values will be used instead.

## Useful commands

List processed outputs:

```bash
ls -la processed_inputs
```

List complete outputs:

```bash
ls -la complete_files
```

Inspect a processed workbook:

```bash
python3 - <<'PY'
import pandas as pd
print(pd.read_excel('processed_inputs/Sidewinder (Rattlesnake) Threat Actor_Sheet1_hash.xlsx').head())
PY
```

Inspect a completed workbook:

```bash
python3 - <<'PY'
import pandas as pd
print(pd.read_excel('complete_files/Sidewinder (Rattlesnake) Threat Actor_Sheet1_hash.xlsx', sheet_name='hash').head())
PY
```

## Development and testing

Install dev dependencies:

```bash
python3 -m pip install -r requirements-dev.txt
```

Run tests:

```bash
pytest
```

## Notes

- The `ingest` command does not move your original selected files; it reads them and writes the processed copies into `processed_inputs/`.
- If no `raw_dir` is configured, the GUI opens a folder choose first, then shows files from that folder for selection.
- Use `config.json` to change folder names or log output paths.
