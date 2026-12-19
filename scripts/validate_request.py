#!/usr/bin/env python3
"""Validate a CV build request and intake routing configuration."""

from __future__ import annotations

import argparse
from pathlib import Path

from common import load_data, print_report

try:
    from jsonschema import Draft202012Validator
except ImportError as exc:  # pragma: no cover
    raise SystemExit("Install jsonschema and PyYAML before using validate_request.py") from exc


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request")
    parser.add_argument("--schema", default=str(Path(__file__).resolve().parents[1] / "schema" / "cv-build-request.schema.json"))
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()
    errors: list[str] = []
    try:
        request = load_data(args.request)
        schema = load_data(args.schema)
        validator = Draft202012Validator(schema)
        for error in sorted(validator.iter_errors(request), key=lambda e: list(e.path)):
            location = ".".join(str(x) for x in error.absolute_path) or "$"
            errors.append(f"{location}: {error.message}")
    except Exception as exc:
        errors.append(str(exc))
    report = {
        "title": "CV build request",
        "status": "fail" if errors else "pass",
        "errors": errors,
        "warnings": [],
        "summary": [f"request: {args.request}", f"schema: {args.schema}"],
    }
    print_report(report, args.as_json)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
