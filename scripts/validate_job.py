#!/usr/bin/env python3
"""Validate a structured job description against the local JSON Schema."""

from __future__ import annotations

import argparse
from pathlib import Path

from common import load_data, print_report

try:
    from jsonschema import Draft202012Validator, FormatChecker
except ImportError as exc:  # pragma: no cover
    raise SystemExit("Install jsonschema and PyYAML before using validate_job.py") from exc


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job")
    parser.add_argument("--schema", default=str(Path(__file__).resolve().parents[1] / "schema" / "job-profile.schema.json"))
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()
    errors: list[str] = []
    try:
        job = load_data(args.job)
        schema = load_data(args.schema)
        validator = Draft202012Validator(schema, format_checker=FormatChecker())
        for error in sorted(validator.iter_errors(job), key=lambda e: list(e.path)):
            location = ".".join(str(x) for x in error.absolute_path) or "$"
            errors.append(f"{location}: {error.message}")
    except Exception as exc:
        errors.append(str(exc))
    report = {
        "title": "structured job profile",
        "status": "fail" if errors else "pass",
        "errors": errors,
        "warnings": [],
        "summary": [f"job: {args.job}", f"schema: {args.schema}"],
    }
    print_report(report, args.as_json)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
