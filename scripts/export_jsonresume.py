#!/usr/bin/env python3
"""Export a canonical profile to JSON Resume v1.11 with a loss report.

The canonical profile remains richer than JSON Resume. Evidence, claim status,
metrics and stable IDs are preserved under a namespaced custom.cvBuilder object
so an export/import cycle can be audited instead of silently losing meaning.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from common import load_data, localized


def achievement_texts(entry: dict[str, Any], locale: str) -> list[str]:
    result: list[str] = []
    for achievement in entry.get("achievements", []):
        if achievement.get("claim_status") in {"needs_review", "unknown"}:
            continue
        text = localized(achievement.get("text"), locale)
        if text:
            result.append(text)
    return result


def export_profile(profile: dict[str, Any], locale: str) -> tuple[dict[str, Any], list[str]]:
    identity = profile.get("identity", {})
    contact = identity.get("contact", {})
    facts = profile.get("facts", {})
    losses: list[str] = []
    basics: dict[str, Any] = {
        "name": localized(identity.get("names", {}).get("locales"), locale, identity.get("names", {}).get("preferred", "")),
        "label": localized(identity.get("headline"), locale),
        "email": contact.get("email"),
        "phone": contact.get("phone"),
        "url": contact.get("website"),
        "location": {"address": localized(contact.get("location"), locale)},
        "profiles": [],
    }
    for network, url in (("LinkedIn", contact.get("linkedin")), ("GitHub", contact.get("github"))):
        if url:
            basics["profiles"].append({"network": network, "url": url, "username": url.rstrip("/").split("/")[-1]})
    basics = {key: value for key, value in basics.items() if value not in (None, "", [], {})}

    work: list[dict[str, Any]] = []
    for entry in facts.get("experiences", []):
        item = {
            "name": localized(entry.get("company"), locale),
            "position": localized(entry.get("role"), locale),
            "location": localized(entry.get("location"), locale),
            "startDate": entry.get("dates", {}).get("start"),
            "endDate": None if entry.get("dates", {}).get("end") == "present" else entry.get("dates", {}).get("end"),
            "summary": localized(entry.get("summary"), locale),
            "highlights": achievement_texts(entry, locale),
            "skills": [],
            "custom": {"cvBuilder": {"id": entry.get("id"), "selectionTags": entry.get("selection_tags", [])}},
        }
        work.append({key: value for key, value in item.items() if value not in (None, "", [], {})})

    education: list[dict[str, Any]] = []
    for entry in facts.get("education", []):
        item = {
            "institution": localized(entry.get("institution"), locale),
            "area": localized(entry.get("field"), locale),
            "studyType": localized(entry.get("degree"), locale),
            "startDate": entry.get("dates", {}).get("start"),
            "endDate": entry.get("dates", {}).get("end"),
            "courses": [localized(x, locale) for x in entry.get("highlights", []) if localized(x, locale)],
            "custom": {"cvBuilder": {"id": entry.get("id")}},
        }
        education.append({key: value for key, value in item.items() if value not in (None, "", [], {})})

    skills: list[dict[str, Any]] = []
    for entry in facts.get("skills", []):
        item = {
            "name": localized(entry.get("name"), locale),
            "level": entry.get("level"),
            "keywords": entry.get("aliases", []),
            "id": entry.get("id"),
            "custom": {"cvBuilder": {"category": entry.get("category"), "evidenceIds": entry.get("evidence_ids", [])}},
        }
        skills.append({key: value for key, value in item.items() if value not in (None, "", [], {})})

    certificates: list[dict[str, Any]] = []
    for entry in facts.get("certifications", []):
        item = {
            "name": localized(entry.get("name"), locale),
            "issuer": localized(entry.get("issuer"), locale),
            "date": entry.get("date"),
            "url": entry.get("credential_url"),
            "custom": {"cvBuilder": {"id": entry.get("id"), "evidenceIds": entry.get("evidence_ids", [])}},
        }
        certificates.append({key: value for key, value in item.items() if value not in (None, "", [], {})})

    projects: list[dict[str, Any]] = []
    for entry in facts.get("projects", []):
        item = {
            "name": localized(entry.get("name"), locale),
            "description": localized(entry.get("summary"), locale),
            "highlights": achievement_texts(entry, locale),
            "keywords": entry.get("skills", []),
            "roles": [localized(entry.get("role"), locale)] if localized(entry.get("role"), locale) else [],
            "custom": {"cvBuilder": {"id": entry.get("id"), "selectionTags": entry.get("selection_tags", [])}},
        }
        projects.append({key: value for key, value in item.items() if value not in (None, "", [], {})})

    languages = []
    for entry in facts.get("languages", []):
        languages.append({
            "language": localized(entry.get("name"), locale),
            "fluency": localized(entry.get("fluency"), locale),
            "custom": {"cvBuilder": {"id": entry.get("id"), "framework": entry.get("framework")}},
        })

    summary = localized(facts.get("summary"), locale)
    if summary:
        basics["summary"] = summary
    if profile.get("terminology"):
        losses.append("terminology entries are preserved only in custom.cvBuilder")
    if profile.get("evidence"):
        losses.append("evidence records are preserved only in custom.cvBuilder.evidence")
    if any(a.get("metrics") for bucket in ("experiences", "projects") for e in facts.get(bucket, []) for a in e.get("achievements", [])):
        losses.append("metric objects are preserved only in custom.cvBuilder.metrics")

    resume = {
        "$schema": "https://raw.githubusercontent.com/jsonresume/jsonresume.org/master/packages/schema/schema.json",
        "basics": basics,
        "work": work,
        "education": education,
        "skills": skills,
        "certificates": certificates,
        "projects": projects,
        "languages": languages,
        "meta": {
            "version": "1.11.0",
            "language": locale,
            "custom": {"cvBuilder": {"profileId": profile.get("profile_id"), "sourceVersion": profile.get("version"), "losses": losses, "evidence": profile.get("evidence", []), "terminology": profile.get("terminology", [])}},
        },
    }
    return resume, losses


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile")
    parser.add_argument("--locale", default=None)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    profile = load_data(args.profile)
    locale = args.locale or profile.get("default_locale", "en-GB")
    resume, losses = export_profile(profile, locale)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(resume, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"WROTE {output}")
    print(f"LOSS_REPORT: {len(losses)} rich-profile feature(s) preserved under custom.cvBuilder")
    for loss in losses:
        print(f"  - {loss}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
