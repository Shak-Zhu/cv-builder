#!/usr/bin/env python3
"""Validate a canonical CV profile and its evidence references."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from common import find_all_ids, load_data, print_report

try:
    from jsonschema import Draft202012Validator, FormatChecker
except ImportError as exc:  # pragma: no cover
    raise SystemExit("Install jsonschema and PyYAML before using validate_profile.py") from exc


def schema_path() -> Path:
    return Path(__file__).resolve().parents[1] / "schema" / "cv-profile.schema.json"


def iter_achievements(profile: dict[str, Any]):
    for bucket in ("experiences", "projects"):
        for parent in profile.get("facts", {}).get(bucket, []):
            for item in parent.get("achievements", []):
                yield f"facts.{bucket}.{parent.get('id')}.achievements.{item.get('id')}", item


def validate_custom(profile: dict[str, Any]) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    all_ids = find_all_ids(profile)
    for item_id, locations in all_ids.items():
        if len(locations) > 1:
            errors.append(f"Duplicate id '{item_id}': {', '.join(locations)}")

    evidence = {x.get("id"): x for x in profile.get("evidence", []) if isinstance(x, dict)}
    for path, achievement in iter_achievements(profile):
        claim_status = achievement.get("claim_status")
        refs = achievement.get("evidence_ids", [])
        missing = [ref for ref in refs if ref not in evidence]
        if missing:
            errors.append(f"{path} references missing evidence: {', '.join(missing)}")
        verified = [evidence[ref] for ref in refs if ref in evidence and evidence[ref].get("verified")]
        if claim_status == "confirmed" and not verified:
            errors.append(f"{path} is confirmed but has no verified evidence")
        if claim_status in {"needs_review", "unknown"}:
            warnings.append(f"{path} is marked {claim_status}; excluded by default from rendered CVs")
        for metric in achievement.get("metrics", []):
            metric_refs = metric.get("evidence_ids", [])
            missing_metric = [ref for ref in metric_refs if ref not in evidence]
            if missing_metric:
                errors.append(f"{path}.metric.{metric.get('id')} references missing evidence: {', '.join(missing_metric)}")
            if not [evidence[ref] for ref in metric_refs if ref in evidence and evidence[ref].get("verified")]:
                warnings.append(f"{path}.metric.{metric.get('id')} has no verified evidence")

    for skill in profile.get("facts", {}).get("skills", []):
        refs = skill.get("evidence_ids", [])
        missing = [ref for ref in refs if ref not in evidence]
        if missing:
            errors.append(f"skill {skill.get('id')} references missing evidence: {', '.join(missing)}")

    for evidence_id, item in evidence.items():
        if item.get("type") == "inferred" and item.get("verified"):
            errors.append(f"Evidence '{evidence_id}' cannot be verified when type is inferred")
        if not item.get("verified"):
            warnings.append(f"Evidence '{evidence_id}' is unverified")

    identity = profile.get("identity", {})
    if not identity.get("names", {}).get("preferred"):
        errors.append("identity.names.preferred is required for a usable CV")
    if not identity.get("contact", {}).get("email"):
        errors.append("identity.contact.email is required for a usable CV")
    if not profile.get("facts", {}).get("experiences") and not profile.get("facts", {}).get("projects"):
        warnings.append("Profile contains no experience or project entries")
    return errors, warnings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile")
    parser.add_argument("--schema", default=str(schema_path()))
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()
    report: dict[str, Any] = {"title": "canonical CV profile", "errors": [], "warnings": [], "summary": []}
    try:
        profile = load_data(args.profile)
        schema = load_data(args.schema)
        validator = Draft202012Validator(schema, format_checker=FormatChecker())
        for error in sorted(validator.iter_errors(profile), key=lambda e: list(e.path)):
            location = ".".join(str(x) for x in error.absolute_path) or "$"
            report["errors"].append(f"{location}: {error.message}")
        custom_errors, warnings = validate_custom(profile) if isinstance(profile, dict) else ([], [])
        report["errors"].extend(custom_errors)
        report["warnings"].extend(warnings)
        report["summary"].append(f"schema: {args.schema}")
        report["summary"].append(f"profile: {args.profile}")
    except Exception as exc:
        report["errors"].append(str(exc))
    report["status"] = "fail" if report["errors"] else "pass"
    print_report(report, args.as_json)
    return 1 if report["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
