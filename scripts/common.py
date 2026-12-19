#!/usr/bin/env python3
"""Shared helpers for the cv-builder skill scripts."""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:  # pragma: no cover - reported by the caller
    yaml = None


LOCALE_FALLBACKS = {
    "en-GB": ["en-GB", "en-US", "zh-Hans", "zh-Hant"],
    "en-US": ["en-US", "en-GB", "zh-Hans", "zh-Hant"],
    "zh-Hans": ["zh-Hans", "zh-Hant", "en-GB", "en-US"],
    "zh-Hant": ["zh-Hant", "zh-Hans", "en-GB", "en-US"],
}


def load_data(path: str | Path) -> Any:
    """Load JSON or YAML without silently accepting an empty file."""
    p = Path(path)
    text = p.read_text(encoding="utf-8")
    if not text.strip():
        raise ValueError(f"Input is empty: {p}")
    if p.suffix.lower() in {".yaml", ".yml"}:
        if yaml is None:
            raise RuntimeError("PyYAML is required to read YAML files")
        value = yaml.safe_load(text)
    else:
        value = json.loads(text)
    if value is None:
        raise ValueError(f"Input has no data: {p}")
    return value


def dump_data(value: Any, path: str | Path | None = None) -> str:
    text = json.dumps(value, ensure_ascii=False, indent=2) + "\n"
    if path:
        Path(path).write_text(text, encoding="utf-8")
    return text


def localized(value: Any, locale: str, default: str = "") -> str:
    """Resolve a localized object deterministically, with explicit fallback."""
    if value is None:
        return default
    if isinstance(value, str):
        return value
    if not isinstance(value, dict):
        return str(value)
    for candidate in LOCALE_FALLBACKS.get(locale, [locale, "en-GB", "zh-Hans"]):
        item = value.get(candidate)
        if isinstance(item, str) and item.strip():
            return item.strip()
    for item in value.values():
        if isinstance(item, str) and item.strip():
            return item.strip()
    return default


def iter_dicts(value: Any):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from iter_dicts(child)
    elif isinstance(value, list):
        for child in value:
            yield from iter_dicts(child)


def normalize_text(value: str) -> str:
    """Normalize width, case and whitespace while keeping Chinese characters."""
    value = unicodedata.normalize("NFKC", value).casefold()
    value = re.sub(r"[\u200b\ufeff]", "", value)
    value = re.sub(r"\s+", " ", value)
    return value.strip()


def text_tokens(value: str) -> set[str]:
    normalized = normalize_text(value)
    return {t for t in re.findall(r"[a-z0-9][a-z0-9+#./-]*|[\u4e00-\u9fff]", normalized) if t}


def collect_localized_strings(value: Any, locale: str) -> list[str]:
    """Collect renderable strings for a locale from a nested profile object."""
    out: list[str] = []
    if isinstance(value, str):
        out.append(value)
    elif isinstance(value, dict):
        if value and all(isinstance(v, str) for v in value.values()):
            chosen = localized(value, locale)
            if chosen:
                out.append(chosen)
        else:
            for child in value.values():
                out.extend(collect_localized_strings(child, locale))
    elif isinstance(value, list):
        for child in value:
            out.extend(collect_localized_strings(child, locale))
    return out


def find_all_ids(profile: dict[str, Any]) -> dict[str, list[str]]:
    """Return every explicit id and its JSON-ish locations."""
    found: dict[str, list[str]] = {}

    def visit(value: Any, path: str):
        if isinstance(value, dict):
            if isinstance(value.get("id"), str):
                found.setdefault(value["id"], []).append(path + ".id")
            for key, child in value.items():
                visit(child, f"{path}.{key}")
        elif isinstance(value, list):
            for i, child in enumerate(value):
                visit(child, f"{path}[{i}]")

    visit(profile, "$")
    return found


def print_report(report: dict[str, Any], as_json: bool = False) -> None:
    if as_json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return
    status = report.get("status", "unknown").upper()
    print(f"{status}: {report.get('title', 'cv-builder report')}")
    for issue in report.get("errors", []):
        print(f"  ERROR   {issue}")
    for issue in report.get("warnings", []):
        print(f"  WARNING {issue}")
    for line in report.get("summary", []):
        print(f"  {line}")
