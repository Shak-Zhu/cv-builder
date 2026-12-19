#!/usr/bin/env python3
"""Check that localized CV editions preserve invariant facts."""

from __future__ import annotations

import argparse
import re
from typing import Any

from common import collect_localized_strings, load_data, localized, print_report


def ids(value: Any) -> set[str]:
    if not isinstance(value, list):
        return set()
    return {str(x.get("id")) for x in value if isinstance(x, dict) and x.get("id")}


def numbers(text: str) -> list[str]:
    return re.findall(r"(?<![A-Za-z])\d+(?:\.\d+)?%?", text)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile")
    parser.add_argument("--locales", nargs=2, default=["en-GB", "zh-Hans"])
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()
    profile = load_data(args.profile)
    left, right = args.locales
    errors: list[str] = []
    warnings: list[str] = []
    for bucket in ("experiences", "education", "skills", "certifications", "projects", "languages"):
        entries = profile.get("facts", {}).get(bucket, [])
        if not entries:
            continue
        for locale in (left, right):
            for entry in entries:
                for key in ("company", "role", "institution", "degree", "field", "name", "category", "title", "summary"):
                    if key in entry and isinstance(entry[key], dict) and not localized(entry[key], locale):
                        errors.append(f"facts.{bucket}.{entry.get('id')}.{key} has no text for {locale}")
                for achievement in entry.get("achievements", []):
                    if not localized(achievement.get("text"), locale):
                        if achievement.get("claim_status") not in {"needs_review", "unknown"}:
                            errors.append(f"{bucket}.{entry.get('id')}.achievement.{achievement.get('id')} has no text for {locale}")

    for bucket in ("experiences", "education", "skills", "certifications", "projects", "languages"):
        left_entries = {x.get("id"): x for x in profile.get("facts", {}).get(bucket, [])}
        right_entries = {x.get("id"): x for x in profile.get("facts", {}).get(bucket, [])}
        if ids(list(left_entries.values())) != ids(list(right_entries.values())):
            errors.append(f"{bucket}: invariant IDs changed between locales")

    for bucket in ("experiences", "projects"):
        for entry in profile.get("facts", {}).get(bucket, []):
            for achievement in entry.get("achievements", []):
                en_text = localized(achievement.get("text"), left)
                zh_text = localized(achievement.get("text"), right)
                # Word order differs between English and Chinese, so compare
                # the numbers as a multiset rather than as an ordered list.
                if sorted(numbers(en_text)) != sorted(numbers(zh_text)):
                    errors.append(f"{bucket}.{entry.get('id')}.{achievement.get('id')}: numeric values differ ({numbers(en_text)} vs {numbers(zh_text)})")

    for entry in profile.get("facts", {}).get("experiences", []):
        dates = entry.get("dates", {})
        if not dates.get("start") or not dates.get("end"):
            errors.append(f"experience {entry.get('id')} has incomplete invariant dates")

    for locale in (left, right):
        strings = collect_localized_strings(profile.get("identity"), locale)
        if not strings:
            warnings.append(f"identity has no renderable strings for {locale}")

    report = {
        "title": f"locale parity ({left} vs {right})",
        "status": "fail" if errors else "pass",
        "errors": errors,
        "warnings": warnings,
        "summary": [f"profile: {args.profile}", f"locales: {left}, {right}"],
    }
    print_report(report, args.as_json)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
