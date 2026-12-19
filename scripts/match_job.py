#!/usr/bin/env python3
"""Match a structured job description to a canonical CV with evidence states.

This is a transparent lexical baseline, not a hiring-probability score. It keeps
requirement text, matched profile entry IDs and possible negation warnings visible
so an agent or human can review the result.
"""

from __future__ import annotations

import argparse
import re
from typing import Any

from common import load_data, normalize_text, print_report


NEGATION_PATTERNS = (
    "not ", "no ", "without ", "never ", "无需", "不需要", "不熟悉", "不会", "无",
)


def localized_values(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [str(x) for x in value.values() if isinstance(x, str)]
    if isinstance(value, list):
        out: list[str] = []
        for item in value:
            out.extend(localized_values(item))
        return out
    return []


def profile_sources(profile: dict[str, Any]) -> list[dict[str, Any]]:
    sources: list[dict[str, Any]] = []
    identity = profile.get("identity", {})
    for field in ("names", "headline", "contact"):
        for text in localized_values(identity.get(field)):
            sources.append({"id": f"identity.{field}", "text": text, "claim_status": "confirmed"})
    facts = profile.get("facts", {})
    for bucket in ("experiences", "projects"):
        for entry in facts.get(bucket, []):
            parent_id = entry.get("id", "unknown")
            for field in ("company", "role", "location", "summary", "name"):
                for text in localized_values(entry.get(field)):
                    sources.append({"id": f"{bucket}.{parent_id}.{field}", "text": text, "claim_status": "confirmed"})
            for achievement in entry.get("achievements", []):
                for text in localized_values(achievement.get("text")):
                    sources.append({
                        "id": f"{bucket}.{parent_id}.achievement.{achievement.get('id', 'unknown')}",
                        "text": text,
                        "claim_status": achievement.get("claim_status", "confirmed"),
                    })
    for bucket in ("skills", "certifications", "languages", "education"):
        for entry in facts.get(bucket, []):
            entry_id = entry.get("id", "unknown")
            for field, value in entry.items():
                if field in {"id", "dates", "evidence_ids"}:
                    continue
                for text in localized_values(value):
                    sources.append({"id": f"{bucket}.{entry_id}.{field}", "text": text, "claim_status": "confirmed"})
    return sources


def has_negation(text: str, start: int) -> bool:
    prefix = normalize_text(text[max(0, start - 28):start + 2])
    return any(prefix.endswith(normalize_text(pattern).strip()) or normalize_text(pattern) in prefix for pattern in NEGATION_PATTERNS)


def find_term(term: str, source_text: str) -> tuple[bool, bool]:
    term_norm = normalize_text(term)
    text_norm = normalize_text(source_text)
    if not term_norm:
        return False, False
    start = text_norm.find(term_norm)
    if start < 0:
        return False, False
    return True, has_negation(text_norm, start)


def match_requirement(requirement: dict[str, Any], sources: list[dict[str, Any]]) -> dict[str, Any]:
    terms = list(dict.fromkeys(requirement.get("terms", []) + requirement.get("aliases", [])))
    matched: list[dict[str, Any]] = []
    negated: list[dict[str, Any]] = []
    for source in sources:
        for term in terms:
            found, is_negated = find_term(term, source["text"])
            if not found:
                continue
            item = {"term": term, "source_id": source["id"], "excerpt": source["text"], "claim_status": source["claim_status"]}
            (negated if is_negated else matched).append(item)
    # Deduplicate same term/source pairs while preserving order.
    unique: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for item in matched:
        key = (item["term"], item["source_id"])
        if key not in seen:
            seen.add(key)
            unique.append(item)
    matched = unique
    verified = [x for x in matched if x["claim_status"] not in {"needs_review", "unknown"}]
    unverified = [x for x in matched if x["claim_status"] in {"needs_review", "unknown"}]
    if verified:
        state = "evidenced"
    elif unverified:
        state = "unverified"
    else:
        state = "gap"
    return {
        "id": requirement.get("id"),
        "text": requirement.get("text"),
        "priority": requirement.get("priority"),
        "category": requirement.get("category"),
        "state": state,
        "matched": matched,
        "possible_negated_matches": negated,
        "review": bool(negated),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile")
    parser.add_argument("job")
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()
    profile = load_data(args.profile)
    job = load_data(args.job)
    results = [match_requirement(item, profile_sources(profile)) for item in job.get("requirements", [])]
    required = [x for x in results if x["priority"] == "required"]
    preferred = [x for x in results if x["priority"] == "preferred"]
    report = {
        "title": f"job match: {job.get('source', {}).get('title', job.get('job_id', 'unknown'))}",
        "status": "pass" if not any(x["state"] == "gap" for x in required) else "review",
        "job_id": job.get("job_id"),
        "requirements": results,
        "summary": [
            f"required evidenced: {sum(x['state'] == 'evidenced' for x in required)}/{len(required)}",
            f"preferred evidenced: {sum(x['state'] == 'evidenced' for x in preferred)}/{len(preferred)}",
            "status is evidence coverage only; it is not a hiring or interview probability",
        ],
        "errors": [],
        "warnings": [
            f"requirement {x['id']} contains a possible negated match; review manually"
            for x in results if x["review"]
        ],
    }
    print_report(report, args.as_json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
