#!/usr/bin/env python3
"""Run artifact-level checks on a generated PDF.

The checks focus on text recoverability and basic delivery hygiene. They do not
claim compatibility with every ATS vendor.
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

try:
    import fitz
except ImportError as exc:  # pragma: no cover
    raise SystemExit("PyMuPDF (fitz) is required to inspect PDFs") from exc

from common import print_report


def extract_fitz(path: Path) -> tuple[str, list[str]]:
    doc = fitz.open(path)
    pages = [page.get_text("text") for page in doc]
    return "\n".join(pages), pages


def extract_pdftotext(path: Path) -> str | None:
    binary = shutil.which("pdftotext")
    if not binary:
        return None
    result = subprocess.run([binary, "-layout", str(path), "-"], text=True, capture_output=True, check=False)
    return result.stdout if result.returncode == 0 else None


def layout_fragments(text: str) -> list[str]:
    """Detect common extraction signs of a broken narrow-column layout."""
    issues: list[str] = []
    if re.search(r"[A-Za-z]{2,}-\\s*\\n\\s*[A-Za-z]{2,}", text):
        issues.append("English word hyphenated across an extracted line")
    if re.search(r"(?:^|\\n)(?:[\\u4e00-\\u9fff]\\n){3,}[\\u4e00-\\u9fff]", text):
        issues.append("three or more consecutive single-character Chinese lines")
    return issues


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf")
    parser.add_argument("--max-pages", type=int, default=2)
    parser.add_argument("--max-mb", type=float, default=2.5)
    parser.add_argument("--must-contain", action="append", default=[])
    parser.add_argument("--no-layout-check", action="store_true", help="Disable broken-line heuristics")
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()
    path = Path(args.pdf)
    errors: list[str] = []
    warnings: list[str] = []
    summary: list[str] = []
    if not path.exists():
        errors.append(f"PDF does not exist: {path}")
    else:
        size_mb = path.stat().st_size / (1024 * 1024)
        if size_mb > args.max_mb:
            errors.append(f"file size {size_mb:.2f} MB exceeds {args.max_mb:.2f} MB")
        try:
            text, pages = extract_fitz(path)
            doc = fitz.open(path)
            page_count = len(doc)
            summary.append(f"pages: {page_count}")
            summary.append(f"text characters: {len(text)}")
            summary.append(f"file size: {size_mb:.2f} MB")
            if page_count > args.max_pages:
                warnings.append(f"page count {page_count} exceeds recommended maximum {args.max_pages}")
            if not text.strip():
                errors.append("PDF has no recoverable text layer")
            empty_pages = [str(i + 1) for i, page_text in enumerate(pages) if not page_text.strip()]
            if empty_pages:
                warnings.append(f"empty text pages: {', '.join(empty_pages)}")
            for needle in args.must_contain:
                if needle not in text:
                    errors.append(f"missing required text: {needle}")
            if not args.no_layout_check:
                for issue in layout_fragments(text):
                    errors.append(f"layout check: {issue}")
            if not shutil.which("pdftotext"):
                warnings.append("pdftotext unavailable; only PyMuPDF extraction was compared")
            else:
                other = extract_pdftotext(path)
                if other is not None:
                    summary.append(f"pdftotext characters: {len(other)}")
                    if not other.strip():
                        errors.append("pdftotext produced no text")
                    if len(other.strip()) < max(10, int(len(text.strip()) * 0.25)):
                        warnings.append("pdftotext recovered substantially less text than PyMuPDF")
        except Exception as exc:
            errors.append(f"PDF inspection failed: {exc}")
    report: dict[str, Any] = {
        "title": f"PDF artifact: {path}",
        "status": "fail" if errors else "pass",
        "errors": errors,
        "warnings": warnings,
        "summary": summary,
    }
    print_report(report, args.as_json)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
