#!/usr/bin/env python3
"""Convert a canonical CV profile into RenderCV v2.8 YAML and optionally render it."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

from common import load_data, localized
try:
    from resolve_variant import resolve as resolve_variant_request
except ImportError:  # pragma: no cover - direct library use can omit routing
    resolve_variant_request = None


def rendercv_binary() -> str | None:
    found = shutil.which("rendercv")
    if found:
        return found
    for candidate in (Path.home() / ".local" / "bin" / "rendercv", Path.home() / ".cargo" / "bin" / "rendercv"):
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    return None


LOCALE_TO_RENDER_CV = {
    "en-GB": "english",
    "en-US": "english",
    "zh-Hans": "mandarin_chinese",
    "zh-Hant": "mandarin_chinese",
}

SECTION_LABELS = {
    "en-GB": {
        "profile": "Profile",
        "experience": "Experience",
        "education": "Education",
        "projects": "Selected Projects",
        "skills": "Skills",
        "certifications": "Certifications",
        "languages": "Languages",
    },
    "en-US": {
        "profile": "Profile",
        "experience": "Experience",
        "education": "Education",
        "projects": "Selected Projects",
        "skills": "Skills",
        "certifications": "Certifications",
        "languages": "Languages",
    },
    "zh-Hans": {
        "profile": "个人简介",
        "experience": "工作经历",
        "education": "教育背景",
        "projects": "代表项目",
        "skills": "专业技能",
        "certifications": "证书与资质",
        "languages": "语言能力",
    },
    "zh-Hant": {
        "profile": "個人簡介",
        "experience": "工作經歷",
        "education": "教育背景",
        "projects": "代表項目",
        "skills": "專業技能",
        "certifications": "證書與資歷",
        "languages": "語言能力",
    },
}

DESIGN_THEMES = {
    "application": "ink",
    "professional-brief": "moderncv",
    "editorial": "ember",
}

STYLE_ALIASES = {
    "gridline": "application",
    "impact-modular": "professional-brief",
    "quiet-editorial": "editorial",
    "cjk-structured": "application",
}

THEME_ALIASES = {
    "classic": "application",
    "ink": "application",
    "moderncv": "professional-brief",
    "ember": "editorial",
}

DESIGN_TOKENS = {
    "application": {
        "name": {"latin": "26pt", "cjk": "25pt"},
        "body": "10.5pt",
        "connections": "9.5pt",
        "section_titles": "1.2em",
        "line_spacing": "0.55em",
        "section_type": "without_line",
        "top_margin": "17mm",
        "bottom_margin": "17mm",
        "left_margin": "18mm",
        "right_margin": "18mm",
        "color": "rgb(36, 71, 94)",
    },
    "professional-brief": {
        "name": {"latin": "30pt", "cjk": "29pt"},
        "body": "10.5pt",
        "connections": "9.5pt",
        "section_titles": "1.25em",
        "line_spacing": "0.6em",
        "section_type": "moderncv",
        "top_margin": "18mm",
        "bottom_margin": "17mm",
        "left_margin": "20mm",
        "right_margin": "20mm",
        "color": "rgb(36, 71, 94)",
    },
    "editorial": {
        "name": {"latin": "30pt", "cjk": "29pt"},
        "body": "10.5pt",
        "connections": "9.5pt",
        "section_titles": "1.25em",
        "line_spacing": "0.6em",
        "section_type": "centered_without_line",
        "top_margin": "19mm",
        "bottom_margin": "19mm",
        "left_margin": "21mm",
        "right_margin": "21mm",
        "color": "rgb(36, 71, 94)",
    },
}


def date_value(value: str | None) -> str | None:
    if not value:
        return None
    return "present" if value.lower() in {"present", "current", "至今"} else value


def active_claim(item: dict[str, Any], include_unverified: bool) -> bool:
    status = item.get("claim_status", "confirmed")
    return include_unverified or status not in {"needs_review", "unknown"}


def resolve_request_config(
    request_path: str | None,
    profile: dict[str, Any],
    locale: str,
    design: str | None,
    market: str | None,
    channel: str | None,
    paper: str | None,
    page_intent: str | None,
) -> dict[str, Any]:
    """Resolve a user-facing request into one concrete render variant."""
    if request_path:
        request = load_data(request_path)
    elif any(value is not None for value in (design, market, channel, paper, page_intent)):
        request = {
            "version": "1.0",
            "input_mode": "auto",
            "conversation_locale": "zh-Hans" if locale.startswith("zh") else "en",
            "output_locales": [locale],
            "market": market or "international",
            "channel": channel or "unspecified",
            "career_stage": "unspecified",
            "design": design or "application",
            "page_intent": page_intent or "auto",
            "paper": paper or ("letter" if locale == "en-US" else "a4"),
        }
    else:
        return {
            "locale": locale,
            "design": design or "application",
            "market": market or "international",
            "channel": channel or "unspecified",
            "paper": paper or ("letter" if locale == "en-US" else "a4"),
            "page_intent": page_intent or "auto",
            "field_policy": {},
        }

    for key, value in (("design", design), ("market", market), ("channel", channel), ("paper", paper), ("page_intent", page_intent)):
        if value is not None:
            request[key] = value
    if not request.get("output_locales"):
        raise ValueError("output_locales is missing; ask whether the user wants Chinese, English, or both")
    if resolve_variant_request is None:
        raise RuntimeError("Variant resolver is unavailable")
    report: dict[str, Any] = {
        "title": "CV variant resolution",
        "status": "fail",
        "errors": [],
        "warnings": [],
        "summary": [],
        "clarifications": [],
        "output_locales": [],
        "variants": [],
    }
    resolve_variant_request(request, report)
    if report.get("status") == "needs_clarification":
        messages = report.get("summary") or ["Output language needs clarification"]
        raise ValueError(messages[-1])
    if report.get("status") != "pass":
        raise ValueError("; ".join(report.get("errors", [])) or "Variant resolution failed")
    requested = [str(item) for item in report.get("output_locales", [])]
    match = next((item for item in report.get("variants", []) if item.get("locale") == locale), None)
    if match is None:
        # A caller may ask for a locale alias while the resolver returns the
        # market default. Keep the explicit requested locale if it is present.
        if locale in requested:
            match = {"locale": locale, "paper": paper or "a4", "design": design or "application", "page_intent": page_intent or "auto", "field_policy": {}}
        else:
            raise ValueError(f"Resolved request does not contain requested locale: {locale}")
    return match | {
        "market": report.get("routing", {}).get("market"),
        "channel": report.get("routing", {}).get("channel"),
        "warnings": report.get("warnings", []),
    }


def rendercv_profile(
    profile: dict[str, Any],
    locale: str,
    theme: str,
    include_unverified: bool,
    current_date: str | None = None,
    variant: dict[str, Any] | None = None,
) -> dict[str, Any]:
    identity = profile["identity"]
    contact = identity["contact"]
    facts = profile["facts"]
    sections: dict[str, list[Any]] = {}
    variant = variant or {}
    design_id = variant.get("style_id") or variant.get("design") or THEME_ALIASES.get(theme, "application")
    design_id = STYLE_ALIASES.get(design_id, design_id)
    tokens = DESIGN_TOKENS.get(design_id, DESIGN_TOKENS["application"])
    labels = SECTION_LABELS.get(locale, SECTION_LABELS["en-GB"])
    summary = localized(facts.get("summary"), locale)
    if summary:
        sections[labels["profile"]] = [summary]

    experience_entries = []
    for entry in facts.get("experiences", []):
        highlights = [
            localized(a.get("text"), locale)
            for a in entry.get("achievements", [])
            if active_claim(a, include_unverified) and localized(a.get("text"), locale)
        ]
        item: dict[str, Any] = {
            "company": localized(entry.get("company"), locale),
            "position": localized(entry.get("role"), locale),
            "start_date": date_value(entry.get("dates", {}).get("start")),
            "end_date": date_value(entry.get("dates", {}).get("end")),
            "location": localized(entry.get("location"), locale),
            "summary": localized(entry.get("summary"), locale),
            "highlights": highlights,
        }
        experience_entries.append({k: v for k, v in item.items() if v not in (None, "", [])})
    if experience_entries:
        sections[labels["experience"]] = experience_entries

    education_entries = []
    for entry in facts.get("education", []):
        highlights = [localized(x, locale) for x in entry.get("highlights", []) if localized(x, locale)]
        institution = localized(entry.get("institution"), locale)
        degree = localized(entry.get("degree"), locale)
        field = localized(entry.get("field"), locale)
        study_summary = " · ".join(x for x in (degree, field) if x)
        item = {
            # Use NormalEntry rather than EducationEntry. RenderCV's classic
            # EducationEntry reserves a narrow degree column; long English
            # degrees and CJK text can otherwise hyphenate or split one glyph
            # per line. Keeping the complete study description in the main
            # text flow is safer for both typography and extraction.
            "name": institution,
            "start_date": date_value(entry.get("dates", {}).get("start")),
            "end_date": date_value(entry.get("dates", {}).get("end")),
            "summary": study_summary,
            "highlights": highlights,
        }
        education_entries.append({k: v for k, v in item.items() if v not in (None, "", [])})
    if education_entries:
        sections[labels["education"]] = education_entries

    project_entries = []
    for entry in facts.get("projects", []):
        highlights = [
            localized(a.get("text"), locale)
            for a in entry.get("achievements", [])
            if active_claim(a, include_unverified) and localized(a.get("text"), locale)
        ]
        item = {
            "name": localized(entry.get("name"), locale),
            "summary": localized(entry.get("summary"), locale),
            "highlights": highlights,
        }
        project_entries.append({k: v for k, v in item.items() if v not in (None, "", [])})
    if project_entries:
        sections[labels["projects"]] = project_entries

    skill_entries = []
    for skill in facts.get("skills", []):
        name = localized(skill.get("name"), locale)
        if name:
            skill_entries.append({"label": name, "details": skill.get("level", "") or ", ".join(skill.get("aliases", []))})
    if skill_entries:
        sections[labels["skills"]] = skill_entries

    cert_entries = []
    for cert in facts.get("certifications", []):
        name = localized(cert.get("name"), locale)
        issuer = localized(cert.get("issuer"), locale)
        if name:
            cert_entries.append({"label": name, "details": issuer})
    if cert_entries:
        sections[labels["certifications"]] = cert_entries

    language_entries = []
    for language in facts.get("languages", []):
        name = localized(language.get("name"), locale)
        fluency = localized(language.get("fluency"), locale)
        if name:
            language_entries.append({"label": name, "details": fluency})
    if language_entries:
        sections[labels["languages"]] = language_entries

    social = []
    if contact.get("linkedin"):
        social.append({"network": "LinkedIn", "username": contact["linkedin"].rstrip("/").split("/")[-1]})
    if contact.get("github"):
        social.append({"network": "GitHub", "username": contact["github"].rstrip("/").split("/")[-1]})

    cv: dict[str, Any] = {
        "name": localized(identity.get("names", {}).get("locales"), locale, identity.get("names", {}).get("preferred", "")),
        "headline": localized(identity.get("headline"), locale),
        "location": localized(contact.get("location"), locale),
        "email": contact.get("email"),
        "phone": contact.get("phone"),
        "website": contact.get("website"),
        "social_networks": social,
        "sections": sections,
    }
    cv = {k: v for k, v in cv.items() if v not in (None, "", [], {})}

    render_locale = LOCALE_TO_RENDER_CV.get(locale, "english")
    font_family = {
        "zh-Hans": "Noto Sans SC",
        "zh-Hant": "PingFang TC",
    }.get(locale, "Source Sans 3")
    theme_name = DESIGN_THEMES.get(design_id, "ink")
    name_size = tokens["name"]["cjk" if locale.startswith("zh") else "latin"]
    resolved_paper = variant.get("paper", "a4")
    page_size = "a4" if resolved_paper == "a4" else "us-letter"
    colors = {
        "body": "rgb(32, 36, 42)",
        "name": tokens["color"],
        "headline": tokens["color"],
        "connections": "rgb(79, 89, 100)",
        "section_titles": tokens["color"],
        "links": tokens["color"],
        "footer": "rgb(110, 118, 126)",
        "top_note": "rgb(110, 118, 126)",
    }
    settings: dict[str, Any] = {}
    if current_date:
        settings["current_date"] = current_date
    return {
        "cv": cv,
        "design": {
            "theme": theme_name,
            "page": {
                "size": page_size,
                "top_margin": tokens["top_margin"],
                "bottom_margin": tokens["bottom_margin"],
                "left_margin": tokens["left_margin"],
                "right_margin": tokens["right_margin"],
            },
            "colors": colors,
            "typography": {
                "line_spacing": tokens["line_spacing"],
                "alignment": "left",
                "font_family": {"body": font_family, "name": font_family, "headline": font_family},
                "font_size": {"body": tokens["body"], "name": name_size, "headline": "10.5pt", "connections": tokens["connections"], "section_titles": tokens["section_titles"]},
            },
            "header": {
                "alignment": "left",
                "connections": {"show_icons": False, "separator": "·", "display_urls_instead_of_usernames": True, "hyperlink": True},
            },
            "links": {"underline": False, "show_external_link_icon": False},
            "section_titles": {"type": tokens["section_type"], "space_above": "0.45cm", "space_below": "0.2cm", "line_thickness": "0.5pt"},
            "sections": {"allow_page_break": True, "space_between_regular_entries": "0.9em", "space_between_text_based_entries": "0.25em", "show_time_spans_in": []},
            "entries": {"short_second_row": False, "side_space": "0cm", "space_between_columns": "0.15cm", "allow_page_break": False, "summary": {"space_above": "0.04cm"}, "highlights": {"space_between_items": "0.06cm", "space_above": "0.04cm", "space_left": "0.1cm"}},
        },
        "locale": {"language": render_locale},
        "settings": settings,
    }


def write_yaml(value: dict[str, Any], output: Path) -> None:
    try:
        import yaml
    except ImportError as exc:  # pragma: no cover
        raise SystemExit("PyYAML is required to emit RenderCV YAML") from exc
    output.parent.mkdir(parents=True, exist_ok=True)
    header = "# yaml-language-server: $schema=https://raw.githubusercontent.com/rendercv/rendercv/refs/tags/v2.8/schema.json\n"
    output.write_text(header + yaml.safe_dump(value, allow_unicode=True, sort_keys=False, width=120), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile")
    parser.add_argument("--locale", default=None, choices=sorted(LOCALE_TO_RENDER_CV))
    parser.add_argument("--theme", default=None, choices=sorted(THEME_ALIASES), help="Legacy RenderCV theme alias")
    parser.add_argument("--request", help="Resolved or partial cv-build request JSON/YAML")
    parser.add_argument("--design", choices=sorted(DESIGN_TOKENS))
    parser.add_argument("--market")
    parser.add_argument("--channel")
    parser.add_argument("--paper", choices=["a4", "letter"])
    parser.add_argument("--page-intent", choices=["auto", "one", "two"])
    parser.add_argument("--output", required=True, help="RenderCV YAML output path")
    parser.add_argument(
        "--backend",
        choices=["rendercv", "visual"],
        default="rendercv",
        help="Backend: RenderCV YAML by default; use visual for a profile-driven Typst PDF",
    )
    parser.add_argument("--render", action="store_true", help="Run rendercv after writing YAML")
    parser.add_argument("--include-unverified", action="store_true")
    parser.add_argument("--current-date", help="Optional YYYY-MM-DD date shown in the RenderCV footer")
    args = parser.parse_args()
    profile = load_data(args.profile)
    locale = args.locale or profile.get("default_locale", "en-GB")
    output = Path(args.output)
    requested_design = args.design or (THEME_ALIASES[args.theme] if args.theme else None)
    variant = resolve_request_config(args.request, profile, locale, requested_design, args.market, args.channel, args.paper, args.page_intent)
    if variant.get("warnings"):
        for warning in variant["warnings"]:
            print(f"WARNING {warning}")
    style_id = variant.get("style_id")
    design_id = variant.get("design", args.design or THEME_ALIASES.get(args.theme or "classic", "application"))
    design_id = STYLE_ALIASES.get(style_id or design_id, design_id)
    if args.backend == "visual":
        try:
            from render_family import render as render_family
        except ImportError as exc:  # pragma: no cover
            print(f"ERROR visual backend is unavailable: {exc}")
            return 2
        # Legacy design names map to the visual families in
        # presets/visual-families.json (application -> classic, and so on).
        try:
            result = render_family(
                profile,
                locale,
                style_id or design_id,
                variant.get("paper", args.paper or ("letter" if locale == "en-US" else "a4")),
                variant.get("page_intent", args.page_intent or "auto"),
                output,
                include_unverified=args.include_unverified,
            )
        except (OSError, RuntimeError, ValueError) as exc:
            print(f"ERROR {exc}")
            return 1
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    write_yaml(rendercv_profile(profile, locale, args.theme, args.include_unverified, args.current_date, variant), output)
    print(f"WROTE {output}")
    if args.render:
        rendercv = rendercv_binary()
        if not rendercv:
            print("ERROR rendercv is not installed; install with: uv tool install 'rendercv[full]'", flush=True)
            return 2
        result = subprocess.run([rendercv, "render", str(output)], check=False)
        return result.returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
