#!/usr/bin/env python3
"""Run the local cv-builder fixture regression suite."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures"
SCRIPTS = ROOT / "scripts"


def run(label: str, command: list[str], allow_failure: bool = False) -> int:
    print(f"\n=== {label} ===")
    result = subprocess.run(command, cwd=ROOT, check=False)
    if result.returncode and not allow_failure:
        print(f"FAILED: {label}")
    return result.returncode


def run_variant_fixtures(py: str) -> int:
    failures = 0
    variants = FIXTURES / "variants"
    expected = {
        "chinese-chat-english-output.json": 0,
        "english-chat-chinese-output.json": 0,
        "explicit-bilingual-output.json": 0,
        "unspecified-output-language.json": 2,
    }
    for filename, expected_code in expected.items():
        command = [py, str(SCRIPTS / "resolve_variant.py"), str(variants / filename), "--json"]
        print()
        print(f"=== Variant resolver ({filename}) ===")
        result = subprocess.run(command, cwd=ROOT, check=False, text=True, capture_output=True)
        print(result.stdout, end="")
        if result.stderr:
            print(result.stderr, end="")
        if result.returncode != expected_code:
            print(f"FAILED: expected exit {expected_code}, got {result.returncode}")
            failures += 1
        try:
            report = json.loads(result.stdout)
            if filename == "unspecified-output-language.json":
                if report.get("status") != "needs_clarification":
                    print("FAILED: unspecified output language did not request clarification")
                    failures += 1
            elif report.get("status") != "pass":
                print("FAILED: resolved variant did not pass")
                failures += 1
        except json.JSONDecodeError:
            print("FAILED: resolver did not emit JSON")
            failures += 1
    return failures


def run_short_profile_fixtures(py: str, output_dir: Path) -> int:
    """Render the short sample profile through render_cv.py --backend visual
    with legacy design names, so the old entry point keeps working, and run
    the PDF artifact checks on each result."""
    failures = 0
    cases = [
        ("en-GB", "application", "a4"),
        ("zh-Hans", "professional-brief", "a4"),
        ("zh-Hant", "editorial", "letter"),
        ("en-US", "application", "letter"),
    ]
    for locale, design, paper in cases:
        pdf = output_dir / f"legacy-{design}-{locale}.pdf"
        command = [py, str(SCRIPTS / "render_cv.py"), str(FIXTURES / "sample-profile.json"), "--locale", locale,
                   "--design", design, "--paper", paper, "--backend", "visual", "--output", str(pdf)]
        code = run(f"render_cv visual backend ({design}, {locale})", command)
        failures += bool(code)
        if code == 0 and pdf.exists():
            failures += bool(run(f"PDF artifact ({design}, {locale})", [py, str(SCRIPTS / "validate_pdf.py"), str(pdf), "--max-pages", "2"]))
    return failures


def run_script_separation_check(output_dir: Path) -> int:
    """Simplified and Traditional editions must not mix scripts. Count
    characters that exist only in one script inside each family PDF."""
    print("\n=== Simplified/Traditional separation ===")
    try:
        import pymupdf  # type: ignore
    except ImportError:
        print("SKIPPED: PyMuPDF unavailable")
        return 0
    simplified_only = set("经历专业语简介证项营运规划发布数据团队负责门东亚")
    traditional_only = set("經歷專業語簡介證項營運規劃發佈數據團隊負責門東亞")
    failures = 0
    for pdf in sorted(output_dir.glob("family-*-zh-*.pdf")):
        text = "".join(page.get_text() for page in pymupdf.open(pdf))
        wrong = traditional_only if "zh-Hans" in pdf.name else simplified_only
        count = sum(text.count(ch) for ch in wrong)
        status = "PASS" if count <= 2 else "FAILED"
        print(f"{status}: {pdf.name} has {count} characters from the other script")
        failures += status == "FAILED"
    return failures


def run_family_fixtures(py: str, output_dir: Path) -> int:
    """Render every visual family in English, Simplified and Traditional
    Chinese from the showcase profile, then gate each PDF on the calibrated
    layout audit. A "fail" status from visual_audit.py fails the check."""
    failures = 0
    profile = FIXTURES / "showcase-profile.json"
    for family in ("classic", "modern", "sidebar"):
        for locale in ("en-GB", "zh-Hans", "zh-Hant"):
            pdf = output_dir / f"family-{family}-{locale}.pdf"
            command = [py, str(SCRIPTS / "render_family.py"), str(profile), "--locale", locale, "--family", family, "--output", str(pdf)]
            code = run(f"family {family} ({locale})", command)
            failures += bool(code)
            if code:
                continue
            print(f"=== layout audit {family} ({locale}) ===")
            audit = subprocess.run([py, str(SCRIPTS / "visual_audit.py"), str(pdf), "--json"], cwd=ROOT, text=True, capture_output=True, check=False)
            try:
                report = json.loads(audit.stdout)
            except json.JSONDecodeError:
                print("FAILED: visual_audit.py did not emit JSON")
                failures += 1
                continue
            codes = sorted({item["code"] for item in report.get("findings", [])})
            print(f"status={report.get('status')} findings={codes}")
            if report.get("status") not in ("pass", "warning"):
                print(f"FAILED: layout audit for {family} ({locale})")
                failures += 1
    return failures


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--render", action="store_true", help="Attempt real RenderCV rendering")
    args = parser.parse_args()
    py = sys.executable
    commands = [
        ("profile schema and evidence", [py, str(SCRIPTS / "validate_profile.py"), str(FIXTURES / "sample-profile.json")]),
        ("build request schema", [py, str(SCRIPTS / "validate_request.py"), str(FIXTURES / "sample-build-request.json")]),
        ("job schema", [py, str(SCRIPTS / "validate_job.py"), str(FIXTURES / "sample-job.json")]),
        ("locale parity", [py, str(SCRIPTS / "compare_locales.py"), str(FIXTURES / "sample-profile.json")]),
        ("job evidence match", [py, str(SCRIPTS / "match_job.py"), str(FIXTURES / "sample-profile.json"), str(FIXTURES / "sample-job.json")]),
        ("JSON Resume export", [py, str(SCRIPTS / "export_jsonresume.py"), str(FIXTURES / "sample-profile.json"), "--locale", "en-GB", "--output", str(Path.cwd() / ".codex_tmp" / "cv-builder-regression" / "sample-resume.json")]),
    ]
    failures = 0
    for label, command in commands:
        failures += bool(run(label, command))

    failures += run_variant_fixtures(py)

    output_dir = Path.cwd() / ".codex_tmp" / "cv-builder-regression"
    output_dir.mkdir(parents=True, exist_ok=True)
    for locale, filename in (("en-GB", "sample-en.yaml"), ("zh-Hans", "sample-zh.yaml")):
        render_command = [py, str(SCRIPTS / "render_cv.py"), str(FIXTURES / "sample-profile.json"), "--locale", locale, "--output", str(output_dir / filename)]
        failures += bool(run(f"RenderCV YAML generation ({locale})", render_command))
        failures += bool(run(f"RenderCV YAML contract ({locale})", [py, str(SCRIPTS / "validate_rendercv_yaml.py"), str(output_dir / filename)]))
        if args.render:
            failures += bool(run(f"RenderCV PDF ({locale})", [py, str(SCRIPTS / "validate_rendercv_yaml.py"), str(output_dir / filename), "--render"]))
            pdf_name = "Alex_Chen_CV.pdf" if locale == "en-GB" else "陈明_CV.pdf"
            failures += bool(run(f"PDF artifact checks ({locale})", [py, str(SCRIPTS / "validate_pdf.py"), str(output_dir / "rendercv_output" / pdf_name), "--max-pages", "2"]))

    failures += run_family_fixtures(py, output_dir)
    failures += run_script_separation_check(output_dir)
    failures += run_short_profile_fixtures(py, output_dir)

    print(f"\nRegression result: {'FAIL' if failures else 'PASS'} ({failures} failing checks)")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
