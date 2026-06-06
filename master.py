import argparse
import logging
import sys
import os
from typing import List, Optional

from vtgodmode import CompleteProcessor, ExcelPreprocessor, HashProcessor, load_config


def setup_logging(log_file: Optional[str]) -> logging.Logger:
    logger = logging.getLogger("VirusTotalGodMode")
    logger.setLevel(logging.INFO)

    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%Y-%m-%d %H:%M:%S")

    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)

    if log_file:
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    return logger


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="VirusTotalGodMode pipeline orchestrator")
    parser.add_argument("--config", default="config.json", help="Path to configuration file")

    subparsers = parser.add_subparsers(dest="command")

    ingest_parser = subparsers.add_parser("ingest", help="Process raw Excel files into processed_inputs")
    ingest_parser.add_argument("--input-dir", help="Directory with raw Excel files")
    ingest_parser.add_argument("--files", nargs="+", help="Specific Excel files to ingest")
    ingest_parser.add_argument("--output-dir", help="Destination for processed files")

    hash_parser = subparsers.add_parser("hash", help="Process hash files in processed_inputs")
    hash_parser.add_argument("--processed-dir", help="Directory containing hash files")

    complete_parser = subparsers.add_parser("complete", help="Build complete summary workbooks")
    complete_parser.add_argument("--processed-dir", help="Directory containing processed files")
    complete_parser.add_argument("--output-dir", help="Directory for complete files")

    all_parser = subparsers.add_parser("all", help="Run the full pipeline end to end")
    all_parser.add_argument("--input-dir", help="Directory with raw Excel files")
    all_parser.add_argument("--files", nargs="+", help="Specific Excel files to ingest")

    return parser.parse_args()


def resolve_input_files(
    preprocessor: ExcelPreprocessor,
    config: dict,
    args: argparse.Namespace,
    logger: logging.Logger,
) -> List[str]:
    if getattr(args, "files", None):
        return args.files

    if getattr(args, "input_dir", None):
        return preprocessor.find_input_files(args.input_dir)

    if config.get("raw_dir"):
        return preprocessor.find_input_files(config["raw_dir"])

    logger.info("No raw input directory configured; opening GUI folder->file selector.")
    selected_files = preprocessor.select_files()
    if not selected_files:
        logger.warning("No files selected.")
        return []

    logger.info("Selected %d files:", len(selected_files))
    for f in selected_files:
        logger.info(" - %s", f)

    return selected_files


def run_ingest(config: dict, args: argparse.Namespace, logger: logging.Logger):
    output_dir = args.output_dir or config.get("processed_dir", "processed_inputs")
    preprocessor = ExcelPreprocessor(output_dir=output_dir)
    file_paths = resolve_input_files(preprocessor, config, args, logger)

    if not file_paths:
        logger.warning("No Excel files to ingest.")
        return

    processed = preprocessor.process_files(file_paths)
    logger.info("Ingest complete. Processed %s files into %s.", len(processed), output_dir)


def run_hash(config: dict, args: argparse.Namespace, logger: logging.Logger):
    processed_dir = args.processed_dir or config.get("processed_dir", "processed_inputs")

    api_keys = config.get("api_keys", [])
    if not api_keys:
        logger.error("No API keys configured. Add api_keys to %s.", args.config)
        return

    processor = HashProcessor(api_keys=api_keys, processed_dir=processed_dir, logger=logger)
    processor.process_all_hash_files()


def run_complete(config: dict, args: argparse.Namespace, logger: logging.Logger):
    processed_dir = args.processed_dir or config.get("processed_dir", "processed_inputs")
    output_dir = args.output_dir or config.get("complete_dir", "complete_files")

    processor = CompleteProcessor(processed_dir=processed_dir, output_dir=output_dir, logger=logger)
    processor.process_all()


def run_all(config: dict, args: argparse.Namespace, logger: logging.Logger):
    ingest_args = argparse.Namespace(
        files=getattr(args, "files", None),
        input_dir=getattr(args, "input_dir", None),
        output_dir=config.get("processed_dir", "processed_inputs"),
    )
    run_ingest(config, ingest_args, logger)
    run_hash(config, argparse.Namespace(processed_dir=config.get("processed_dir", "processed_inputs")), logger)
    run_complete(config, argparse.Namespace(processed_dir=config.get("processed_dir", "processed_inputs"), output_dir=config.get("complete_dir", "complete_files")), logger)


def main() -> int:
    args = parse_args()
    config = load_config(args.config)
    logger = setup_logging(config.get("log_file"))

    if args.command == "ingest":
        run_ingest(config, args, logger)
    elif args.command == "hash":
        run_hash(config, args, logger)
    elif args.command == "complete":
        run_complete(config, args, logger)
    elif args.command == "all":
        run_all(config, args, logger)
    else:
        logger.error("No command provided. Use ingest, hash, complete, or all.")
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
