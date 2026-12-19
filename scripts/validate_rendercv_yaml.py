#!/usr/bin/env python3
"""Validate generated RenderCV YAML using basic v2.8 contract checks."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
from pathlib import Path

from common import load_data, print_report


def rendercv_binary() -> str | None:
    found = shutil.which("rendercv")
    if found:
        return found
    for candidate in (Path.home() / ".local" / "bin" / "rendercv", Path.home() / ".cargo" / "bin" / "rendercv"):
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("yaml_file")
    parser.add_argument("--render", action="store_true")
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()
    errors: list[str] = []
    warnings: list[str] = []
    summary: list[str] = []
    try:
        data = load_data(args.yaml_file)
        if not isinstance(data, dict) or "cv" not in data:
            errors.append("generated YAML must contain a cv mapping")
        design = data.get("design", {}) if isinstance(data, dict) else {}
        if design.get("page", {}).get("size") not in {"a4", "us-letter", "a4paper", "letterpaper"}:
            warnings.append("design.page.size is not a recognised RenderCV v2.8 size")
        if "font_size" in design or "page_size" in design:
            errors.append("legacy flat design keys detected; use design.page and design.typography")
        summary.append(f"yaml: {args.yaml_file}")
        summary.append(f"sections: {len(data.get('cv', {}).get('sections', {}))}")
    except Exception as exc:
        errors.append(str(exc))
    if args.render:
        binary = rendercv_binary()
        if not binary:
            errors.append("rendercv is not installed; install with: uv tool install 'rendercv[full]'")
        elif not errors:
            result = subprocess.run([binary, "render", args.yaml_file], text=True, capture_output=True, check=False)
            summary.append(result.stdout.strip()[-1000:])
            if result.returncode:
                errors.append(result.stderr.strip()[-2000:] or f"rendercv exited {result.returncode}")
    report = {"title": "RenderCV YAML", "status": "fail" if errors else "pass", "errors": errors, "warnings": warnings, "summary": summary}
    print_report(report, args.as_json)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
