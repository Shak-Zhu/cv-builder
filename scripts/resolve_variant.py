#!/usr/bin/env python3
"""Resolve CV market and language presets from a partial JSON or YAML build request."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from common import load_data, print_report

try:
    from jsonschema import Draft202012Validator
except ImportError as exc:  # pragma: no cover
    raise SystemExit("Install jsonschema before using resolve_variant.py") from exc


ROOT = Path(__file__).resolve().parents[1]
DESIGN_PAGES = {
    "professional-brief": "one", "impact-modular": "one",
    "editorial": "two", "quiet-editorial": "two",
}
PAGE_COUNT = {"one": 1, "two": 2}
EXIT_CODES = {"pass": 0, "fail": 1, "needs_clarification": 2}


def request_validator() -> Draft202012Validator:
    """Reuse the build-request vocabulary while accepting unfinished intake."""
    schema = load_data(ROOT / "schema" / "cv-build-request.schema.json")
    schema["required"] = ["version"]
    properties = schema["properties"]
    properties["conversation_locale"]["enum"].append("zh-Hant")
    output = properties["output_locales"]
    output["minItems"] = 0
    output["items"]["enum"].extend(("en", "zh"))
    for key in ("market_locale", "channel_locale"):
        properties[key] = {"type": "string", "pattern": "^[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*$"}
    properties["page_limit"] = {"type": "integer", "minimum": 1}
    return Draft202012Validator(schema)


def output_question(locale: str | None, questions: dict[str, str]) -> dict[str, Any]:
    languages = [locale] if locale in questions else ["en", "zh-Hans"]
    return {
        "field": "output_locales",
        "messages": {language: questions[language] for language in languages},
        "choices": [["zh"], ["en"], ["zh", "en"]],
    }


def resolve_editions(
    requested: list[str], market_locale: str | None, market_preset: dict, locales: dict
) -> list[str]:
    """Choose a regional locale only after the user has selected its language."""
    resolved = []
    for choice in requested:
        if choice in locales:
            resolved.append(choice)
        elif market_locale in locales and locales[market_locale]["language"] == choice:
            resolved.append(market_locale)
        else:
            resolved.append(market_preset["output_defaults"][choice])
    return resolved


def resolve_pages(request: dict, market: dict, channel: dict, warnings: list[str]) -> dict:
    design = request.get("style_id") or request.get("design", "application")
    if design == "gridline":
        design = "application"
    elif design == "impact-modular":
        design = "professional-brief"
    elif design == "quiet-editorial":
        design = "editorial"
    design_intent = DESIGN_PAGES.get(design)
    intent = request.get("page_intent", "auto")
    if design_intent:
        if intent not in ("auto", design_intent):
            raise ValueError(f"page_intent: {design} requires {design_intent} page intent")
        intent = design_intent

    requested_limit = request.get("page_limit")
    channel_limit = channel.get("page_limit")
    limits = [limit for limit in (requested_limit, channel_limit) if limit is not None]
    limit = min(limits, default=None)
    if requested_limit and channel_limit and requested_limit > channel_limit:
        warnings.append(f"page_limit: channel cap of {channel_limit} takes precedence")

    if intent in PAGE_COUNT:
        targets = [PAGE_COUNT[intent]]
        if limit is not None and targets[0] > limit:
            raise ValueError(f"page_intent: {intent} exceeds the {limit}-page limit")
    elif request.get("channel") == "academic" or request.get("career_stage") == "academic":
        targets = []
    else:
        market_targets = market["page_targets"]
        targets = market_targets.get(request.get("career_stage"), market_targets["default"])
        if limit is not None:
            targets = [pages for pages in targets if pages <= limit]
    return {"design": design, "page_intent": intent, "page_targets": targets, "page_limit": limit}


def resolve(request: Any, report: dict[str, Any]) -> None:
    errors = sorted(request_validator().iter_errors(request), key=lambda e: tuple(map(str, e.absolute_path)))
    for error in errors:
        location = ".".join(map(str, error.absolute_path)) or "$"
        report["errors"].append(f"{location}: {error.message}")
    if report["errors"]:
        return

    market_config = load_data(ROOT / "presets" / "markets.json")
    locale_config = load_data(ROOT / "presets" / "locales.json")
    report["preset_versions"] = {"markets": market_config["version"], "locales": locale_config["version"]}
    channel = request.get("channel", "unspecified")
    channel_preset = market_config["channels"].get(channel, {})
    required_market = channel_preset.get("market")
    market = request.get("market", "unspecified")
    if required_market and market == "unspecified":
        market = required_market
        report["warnings"].append(f"market: {channel} channel uses the {market} market")
    elif required_market and market != required_market:
        raise ValueError(f"market: {channel} channel requires {required_market}")
    preset_name = "international" if market == "unspecified" else market
    if market == "unspecified":
        report["warnings"].append("market: unspecified; using international defaults")
    market_preset = market_config["markets"][preset_name]
    report["routing"] = {
        "conversation_locale": request.get("conversation_locale"),
        "market": market,
        "market_locale": request.get("market_locale", market_preset["locale"]),
        "channel": channel,
        "channel_locale": request.get("channel_locale"),
        "career_stage": request.get("career_stage", "unspecified"),
    }
    report["market_preset"] = preset_name

    locales = locale_config["editions"]
    requested = request.get("output_locales", [])
    families = {locales[item]["language"] if item in locales else item for item in requested}
    if len(families) != len(requested):
        raise ValueError("output_locales: select at most one English and one Chinese edition")

    layout = resolve_pages(request, market_preset, channel_preset, report["warnings"])
    if layout["design"] != "application" and channel_preset.get("application_layout_preferred"):
        report["warnings"].append(f"design: {channel} prefers the application layout")

    if not requested:
        question = output_question(
            report["routing"]["conversation_locale"], locale_config["output_language_questions"]
        )
        report["status"] = "needs_clarification"
        report["clarifications"].append(question)
        report["summary"].extend(question["messages"].values())
        return

    field_policy = market_config["attachment_defaults"].copy()
    if channel == "direct-recruiter":
        field_policy.update(market_preset.get("direct_recruiter_field_policy", {}))
    field_policy.update(request.get("field_policy", {}))
    if field_policy["photo"] == "include" and layout["design"] == "application":
        report["warnings"].append("field_policy.photo: the application layout is intended for photo-free CVs")

    edition_locales = resolve_editions(requested, report["routing"]["market_locale"], market_preset, locales)
    report["output_locales"] = edition_locales
    report["fields_to_check_in_form"] = channel_preset.get("fields_to_check_in_form", [])
    paper = request.get("paper", market_preset["paper"])
    for locale in edition_locales:
        report["variants"].append({
            "locale": locale,
            "locale_preset": locales[locale],
            "paper": paper,
            **layout,
            "field_policy": field_policy.copy(),
            "style_id": request.get("style_id") or request.get("design", "application"),
            "visual_preference": request.get("visual_preference", "unspecified"),
        })
        report["summary"].append(f"{locale}: {market} / {channel} / {paper.upper()} / {layout['design']}")
    report["status"] = "pass"


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Exit codes: 0 resolved, 1 invalid, 2 output-language clarification needed.",
    )
    parser.add_argument("request", help="Build request; use output_locales en, zh or explicit locale tags")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit the full resolution report")
    args = parser.parse_args()
    report: dict[str, Any] = {
        "title": "CV variant resolution",
        "status": "fail",
        "errors": [],
        "warnings": [],
        "summary": [f"request: {args.request}"],
        "clarifications": [],
        "output_locales": [],
        "variants": [],
    }
    try:
        request = load_data(args.request)
    except Exception as exc:
        report["errors"].append(f"Cannot read request: {exc}")
    else:
        try:
            resolve(request, report)
        except (KeyError, OSError) as exc:
            report["errors"].append(f"Cannot load variant configuration: {exc}")
        except ValueError as exc:
            report["errors"].append(str(exc))
    print_report(report, args.as_json)
    return EXIT_CODES[report["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
