#!/usr/bin/env python3
"""Render a canonical profile with one of the visual families.

Families (classic, modern, sidebar) live in presets/visual-families.json.
Each family uses one matched type system so the English and Chinese editions
look like the same document. Fonts load only from the skill's fonts/
directory (run scripts/fetch_fonts.py once), which keeps the output identical
on every machine. A stable hash of the profile picks the palette, so two
people using the skill get different but controlled colours. Pass --palette
to override the choice.

The script fits the content to the page by tightening spacing in small steps.
It never drops facts to make a page fit. If one page is required and the
content still overflows at the tightest step, it reports a fit conflict.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from common import load_data, localized

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "templates" / "cv-families.typ"
FAMILIES = ROOT / "presets" / "visual-families.json"
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

LABELS = {
    "en": {"summary": "Profile", "experience": "Experience", "projects": "Selected projects", "education": "Education",
           "skills": "Skills", "certifications": "Certifications", "languages": "Languages", "skills_block": "Skills & credentials",
           "present": "Present", "groups": {"method": "Methods", "domain": "Domains", "tools": "Tools"}},
    "zh-Hans": {"summary": "个人简介", "experience": "工作经历", "projects": "代表项目", "education": "教育背景",
                "skills": "专业技能", "certifications": "证书", "languages": "语言", "skills_block": "技能与证书",
                "present": "至今", "groups": {"method": "方法", "domain": "领域", "tools": "工具"}},
    "zh-Hant": {"summary": "個人簡介", "experience": "工作經歷", "projects": "代表專案", "education": "教育背景",
                "skills": "專業技能", "certifications": "證照", "languages": "語言", "skills_block": "技能與證照",
                "present": "至今", "groups": {"method": "方法", "domain": "領域", "tools": "工具"}},
}
FONTS_DIR = ROOT / "fonts"

# Spacing steps, loosest first. The renderer keeps the loosest step that still
# fits the target page count, so short CVs breathe and long CVs tighten. Each
# step scales gaps and leading and nudges the body size. The tightest step
# still respects the readability floor below.
FIT_STEPS = [
    {"gap": 1.85, "leading": 1.2, "body": 0.6},
    {"gap": 1.7, "leading": 1.18, "body": 0.5},
    {"gap": 1.55, "leading": 1.16, "body": 0.4},
    {"gap": 1.42, "leading": 1.13, "body": 0.35},
    {"gap": 1.3, "leading": 1.1, "body": 0.3},
    {"gap": 1.15, "leading": 1.05, "body": 0.15},
    {"gap": 1.0, "leading": 1.0, "body": 0.0},
    {"gap": 0.88, "leading": 0.95, "body": -0.2},
    {"gap": 0.76, "leading": 0.9, "body": -0.4},
    {"gap": 0.66, "leading": 0.87, "body": -0.6},
]
NORMAL_STEP = 6
BODY_FLOOR = {"latin": 9.6, "cjk": 9.2}


def typst_module():
    try:
        import typst  # type: ignore
        return typst
    except ImportError:
        for candidate in sorted(Path.home().glob(".local/share/uv/tools/rendercv/lib/python*/site-packages")):
            sys.path.insert(0, str(candidate))
            try:
                import typst  # type: ignore
                return typst
            except ImportError:
                continue
    raise RuntimeError("Python Typst binding is unavailable; install rendercv[full] or the typst package.")


def font_paths() -> list[str]:
    if not any(FONTS_DIR.glob("*.otf")) or not any(FONTS_DIR.glob("SourceSerif4-*.ttf")):
        raise RuntimeError("bundled fonts are missing; run: python3 scripts/fetch_fonts.py")
    return [str(FONTS_DIR)]


def lang_key(locale: str) -> str:
    return locale if locale in ("zh-Hans", "zh-Hant") else "en"


def pick(value: Any, locale: str, path: str, missing: list[str]) -> str:
    if locale == "zh-Hant":
        if isinstance(value, dict):
            text = value.get("zh-Hant")
            if isinstance(text, str) and text.strip():
                return text.strip()
            if value:
                missing.append(path)
            return ""
        return value or ""
    return localized(value, locale)


def fmt_date(value: str | None, locale: str) -> str:
    if not value:
        return ""
    if value.lower() in {"present", "current", "至今"}:
        return LABELS[lang_key(locale)]["present"]
    parts = value.split("-")
    if len(parts) == 1:
        return parts[0]
    if locale.startswith("zh"):
        return f"{parts[0]}.{int(parts[1]):02d}"
    return f"{MONTHS[int(parts[1]) - 1]} {parts[0]}"


def span(dates: dict[str, Any], locale: str) -> str:
    start, end = fmt_date(dates.get("start"), locale), fmt_date(dates.get("end"), locale)
    if start and end:
        # Chinese CVs set the range closed up (2022.03–至今); English uses a
        # spaced en dash (Mar 2022 – Present).
        return f"{start}–{end}" if locale.startswith("zh") else f"{start} – {end}"
    return start or end


def active(item: dict[str, Any], include_unverified: bool) -> bool:
    return include_unverified or item.get("claim_status", "confirmed") not in {"needs_review", "unknown"}


def bare_url(url: str) -> str:
    return re.sub(r"^https?://(www\.)?", "", url or "").rstrip("/")


def choose(options: list[dict[str, Any]], seed: int, override: str | None, kind: str) -> dict[str, Any]:
    if override:
        for item in options:
            if item["id"] == override:
                return item
        raise ValueError(f"unknown {kind} '{override}'; choose from {[o['id'] for o in options]}")
    return options[seed % len(options)]


def resolve_style(family_id: str, locale: str, seed_text: str, palette: str | None) -> dict[str, Any]:
    config = load_data(FAMILIES)
    family_id = config["aliases"].get(family_id, family_id)
    if family_id not in config["families"]:
        raise ValueError(f"unknown visual family '{family_id}'")
    fam = config["families"][family_id]
    seed = int(hashlib.sha256(seed_text.encode("utf-8")).hexdigest(), 16)
    pal = choose(fam["palettes"], seed, palette, "palette")
    script = "cjk" if locale.startswith("zh") else "latin"
    # Latin letters and digits always use the Latin face of the same type
    # system; Chinese characters fall through to the matching SC or TC face.
    # English editions still list a CJK face so a stray Chinese name renders.
    cjk_locale = locale if locale.startswith("zh") else "zh-Hans"
    fonts = {}
    for role, system in fam["type"].items():
        faces = config["type_systems"][system]
        fonts[role] = [faces["latin"], faces[cjk_locale]]
    return {
        "family": family_id,
        "type_system": fam["type"]["body"],
        "palette": pal["id"],
        "ats_safe": fam["ats_safe"],
        "section_style": fam["section_style"],
        "fonts": fonts,
        "colors": {k: pal[k] for k in ("ink", "muted", "accent", "rule", "panel")},
        "margin": dict(fam["margin"]),
        "size": dict(fam["size"][script]),
        "script": script,
    }


def build_data(profile: dict[str, Any], locale: str, paper: str, include_unverified: bool) -> dict[str, Any]:
    missing: list[str] = []
    facts = profile["facts"]
    identity = profile["identity"]
    contact = identity["contact"]
    labels = LABELS[lang_key(locale)]
    p = lambda value, path: pick(value, locale, path, missing)  # noqa: E731

    def entries(items: list[dict[str, Any]], kind: str, bucket: str) -> list[dict[str, Any]]:
        out = []
        for i, e in enumerate(items):
            base = f"facts.{bucket}[{i}]"
            if kind == "job":
                name, role = p(e.get("company"), base + ".company"), p(e.get("role"), base + ".role")
                place, date = p(e.get("location"), base + ".location"), span(e.get("dates", {}), locale)
            elif kind == "project":
                name, role, place, date = p(e.get("name"), base + ".name"), p(e.get("role"), base + ".role"), "", ""
            else:
                degree, fld = p(e.get("degree"), base + ".degree"), p(e.get("field"), base + ".field")
                name, role, place, date = p(e.get("institution"), base + ".institution"), " · ".join(x for x in (degree, fld) if x), "", span(e.get("dates", {}), locale)
            if kind == "edu":
                bullets = [p(h, f"{base}.highlights[{j}]") for j, h in enumerate(e.get("highlights", []))]
            else:
                bullets = [p(a.get("text"), f"{base}.achievements[{j}].text") for j, a in enumerate(e.get("achievements", [])) if active(a, include_unverified)]
            out.append({"id": e.get("id", f"{bucket}-{i}"), "kind": kind, "name": name, "role": role, "place": place,
                        "date": date, "summary": p(e.get("summary"), base + ".summary"), "bullets": [b for b in bullets if b]})
        return out

    jobs = entries(facts.get("experiences", []), "job", "experiences")
    projects = entries(facts.get("projects", []), "project", "projects")
    education = entries(facts.get("education", []), "edu", "education")

    groups: dict[str, list[str]] = {}
    for i, s in enumerate(facts.get("skills", [])):
        name = p(s.get("name"), f"facts.skills[{i}].name")
        if name:
            groups.setdefault(s.get("category", "other"), []).append(name)
    skill_groups = [{"label": labels["groups"].get(k, k.title()), "items": v} for k, v in groups.items()]

    certs = []
    for i, c in enumerate(facts.get("certifications", [])):
        name = p(c.get("name"), f"facts.certifications[{i}].name")
        issuer = p(c.get("issuer"), f"facts.certifications[{i}].issuer")
        detail = ", ".join(x for x in (issuer, c.get("date", "")) if x)
        if name:
            certs.append({"name": name, "detail": detail})
    langs = []
    for i, l in enumerate(facts.get("languages", [])):
        name = p(l.get("name"), f"facts.languages[{i}].name")
        if name:
            langs.append({"name": name, "detail": p(l.get("fluency"), f"facts.languages[{i}].fluency")})

    comma = "、" if locale.startswith("zh") else ", "
    rows = [{"label": g["label"], "value": comma.join(g["items"])} for g in skill_groups]
    if certs:
        fmt = (lambda c: f"{c['name']}（{c['detail']}）") if locale.startswith("zh") else (lambda c: f"{c['name']} ({c['detail']})")
        rows.append({"label": labels["certifications"], "value": comma.join(fmt(c) for c in certs)})
    if langs:
        fmt = (lambda l: f"{l['name']}（{l['detail']}）") if locale.startswith("zh") else (lambda l: f"{l['name']} ({l['detail']})")
        rows.append({"label": labels["languages"], "value": comma.join(fmt(l) for l in langs)})

    impacts = []
    for bucket in ("experiences", "projects"):
        for i, e in enumerate(facts.get(bucket, [])):
            for a in e.get("achievements", []):
                if not active(a, include_unverified):
                    continue
                for m in a.get("metrics", []):
                    value, label = str(m.get("value", "")).strip(), p(m.get("label"), f"metric {m.get('id')}.label")
                    if value and label and m.get("evidence_ids"):
                        impacts.append({"value": value.replace(" to ", " → "), "label": label})

    name = p(identity["names"].get("locales"), "identity.names.locales") or identity["names"].get("preferred", "")
    first, _, last = name.rpartition(" ") if not locale.startswith("zh") else ("", "", "")
    contacts = [p(contact.get("location"), "identity.contact.location"), contact.get("email", ""), contact.get("phone", ""),
                bare_url(contact.get("website", "")), bare_url(contact.get("linkedin", ""))]
    if missing:
        raise ValueError("zh-Hant profile is missing Traditional Chinese text at: " + ", ".join(sorted(set(missing))[:12]))
    return {
        "locale": locale, "is_cjk": locale.startswith("zh"),
        "lang": "zh" if locale.startswith("zh") else "en",
        "region": {"zh-Hans": "CN", "zh-Hant": "TW", "en-US": "US"}.get(locale, "GB"),
        "paper": paper, "name": name, "name_first": first, "name_last": last,
        "headline": p(identity.get("headline"), "identity.headline"),
        "contacts": [c for c in contacts if c], "summary": p(facts.get("summary"), "facts.summary"),
        "jobs": jobs, "projects": projects, "education": education,
        "skill_groups": skill_groups, "certs": certs, "langs": langs, "extra_rows": rows,
        "impacts": impacts[:3], "labels": labels,
    }


def apply_step(style: dict[str, Any], step: dict[str, float]) -> dict[str, Any]:
    s = json.loads(json.dumps(style))
    size = s["size"]
    for key in ("entry_gap", "bullet_gap", "section_gap"):
        size[key] = round(size[key] * step["gap"], 2)
    size["leading"] = round(size["leading"] * step["leading"], 3)
    size["body"] = max(BODY_FLOOR[s["script"]], round(size["body"] + step["body"], 2))
    s["margin"]["top"] = round(s["margin"]["top"] * (0.85 + 0.15 * step["gap"]), 1)
    s["margin"]["bottom"] = round(s["margin"]["bottom"] * (0.85 + 0.15 * step["gap"]), 1)
    return s


def compile_pages(typst: Any, data: dict[str, Any], workdir: Path, output: Path | None) -> int:
    (workdir / "cv-data.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    pages = typst.compile(input=workdir / "cv.typ", root=workdir, format="png", ppi=12, font_paths=font_paths(), ignore_system_fonts=True)
    count = len(pages) if isinstance(pages, list) else 1
    if output is not None:
        typst.compile(input=workdir / "cv.typ", root=workdir, output=output, font_paths=font_paths(), ignore_system_fonts=True)
    return count


def verify_pdf(pdf: Path, data: dict[str, Any]) -> dict[str, Any]:
    try:
        import pymupdf as fitz  # type: ignore
    except ImportError:
        try:
            import fitz  # type: ignore
        except ImportError:
            return {"verified": False, "reason": "PyMuPDF unavailable"}
    doc = fitz.open(pdf)
    text = "".join(page.get_text("text") for page in doc)
    expected = 595.276 if data["paper"] == "a4" else 612.0
    if abs(doc[0].rect.width - expected) > 1:
        raise RuntimeError(f"unexpected paper width {doc[0].rect.width:.1f}")
    # Section labels may be set in capitals or letterspaced, so compare
    # case-insensitively and ignore whitespace inserted by extraction.
    folded = re.sub(r"\s+", "", text).casefold()
    for required in (data["name"], data["labels"]["experience"]):
        if re.sub(r"\s+", "", required).casefold() not in folded:
            raise RuntimeError(f"PDF text is missing: {required}")
    leaks = [s for s in ("data.at(", "item.at(", "#let", "metadata(") if s in text]
    if leaks:
        raise RuntimeError(f"template code leaked into the PDF: {leaks}")
    fonts: list[str] = []
    if shutil.which("pdffonts"):
        rows = subprocess.run(["pdffonts", str(pdf)], capture_output=True, text=True, check=False).stdout.splitlines()[2:]
        for row in rows:
            cols = row.split()
            if len(cols) >= 8:
                if cols[-5] != "yes" or cols[-3] != "yes":
                    raise RuntimeError(f"font not embedded with a Unicode map: {row[:36].strip()}")
                fonts.append(row[:36].strip().split("+")[-1])
    return {"verified": True, "pages": len(doc), "text_characters": len(text), "fonts": fonts}


def render(profile: dict[str, Any], locale: str, family: str, paper: str, page_intent: str, output: Path,
           include_unverified: bool = False, palette: str | None = None) -> dict[str, Any]:
    data = build_data(profile, locale, paper, include_unverified)
    seed_text = profile.get("profile_id", "") + "|" + family
    base = resolve_style(family, locale, seed_text, palette)
    page_w, page_h = (210.0, 297.0) if paper == "a4" else (215.9, 279.4)
    text_w = page_w - 2 * base["margin"]["x"]
    data["geometry"] = {"page_w": page_w, "page_h": page_h, "panel_w": round(text_w * 0.30, 2)}
    limit = {"one": 1, "two": 2, "auto": 2}[page_intent]
    typst = typst_module()
    output.parent.mkdir(parents=True, exist_ok=True)
    chosen = None
    with tempfile.TemporaryDirectory(prefix="cv-family-") as temp:
        workdir = Path(temp)
        shutil.copy2(TEMPLATE, workdir / "cv.typ")
        attempts = []
        for index, step in enumerate(FIT_STEPS):
            style = apply_step(base, step)
            data["style"] = style
            pages = compile_pages(typst, data, workdir, None)
            attempts.append(pages)
            # auto prefers one page when the content nearly fits; otherwise two.
            target = 1 if page_intent in ("one", "auto") else 2
            if pages <= target:
                chosen = (index, style, pages)
                break
        if chosen is None:
            if page_intent == "one":
                raise RuntimeError(f"fit conflict: content needs {attempts[-1]} pages at the tightest readable spacing; choose two pages or remove content explicitly")
            index, style = NORMAL_STEP, apply_step(base, FIT_STEPS[NORMAL_STEP])
            data["style"] = style
            pages = compile_pages(typst, data, workdir, None)
            if pages > limit:
                raise RuntimeError(f"fit conflict: content needs {pages} pages; the limit is {limit}")
            chosen = (index, style, pages)
        data["style"] = chosen[1]
        compile_pages(typst, data, workdir, output)
    result = verify_pdf(output, data)
    result.update({"pdf": str(output), "family": base["family"], "type_system": base["type_system"], "palette": base["palette"],
                   "ats_safe": base["ats_safe"], "fit_step": chosen[0], "locale": locale, "page_intent": page_intent})
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("profile")
    parser.add_argument("--locale", required=True, choices=["en-GB", "en-US", "zh-Hans", "zh-Hant"])
    parser.add_argument("--family", default="classic", help="classic, modern, sidebar, or a legacy alias such as application")
    parser.add_argument("--paper", choices=["a4", "letter"])
    parser.add_argument("--page-intent", default="auto", choices=["auto", "one", "two"])
    parser.add_argument("--palette")
    parser.add_argument("--output", required=True)
    parser.add_argument("--include-unverified", action="store_true")
    args = parser.parse_args()
    paper = args.paper or ("letter" if args.locale == "en-US" else "a4")
    try:
        result = render(load_data(args.profile), args.locale, args.family, paper, args.page_intent, Path(args.output),
                        args.include_unverified, args.palette)
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"ERROR: {exc}")
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

