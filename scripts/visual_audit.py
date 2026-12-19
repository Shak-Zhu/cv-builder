#!/usr/bin/env python3
"""Read-only geometric proxy audit for CV PDFs.

This utility deliberately does not claim to judge visual quality. It measures
page geometry and text-layout proxies that can expose possible layout problems:
content occupancy, whitespace, balance, line length, heading-like lines,
isolated headings, and density differences between pages.

The command always emits JSON on stdout. --json is retained as an explicit
machine-output flag for callers that prefer to state that contract; JSON is
also the default so the utility remains useful in shell pipelines.
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
import re
import sys
from pathlib import Path
from typing import Any, Iterable, Sequence


TOOL_NAME = "cv-builder.visual_audit"
TOOL_VERSION = "0.1.0"
POINTS_PER_INCH = 72.0
MM_PER_INCH = 25.4

# Diagnostics, not a design score. Calibrated on 2026-12-19 against
# well-regarded public CVs (Awesome-CV, sb2nov, Deedy, AltaCV, Jake's resume):
# their pages measure line-box occupancy 0.17-0.40, top/bottom balance up to
# about 0.27, and long lines near the full measure because dates sit flush
# right. Thresholds below accept those pages and still flag the clearly
# broken ones (for example a continuation page that is 64% empty).
THRESHOLDS: dict[str, Any] = {
    "effective_content_occupancy": {
        "warning_low": 0.15,
        "fail_low": 0.10,
        "warning_high": 0.90,
        "fail_high": 0.97,
    },
    "top_whitespace_ratio": {"warning": 0.28, "fail": 0.42},
    "bottom_whitespace_ratio": {"warning": 0.15, "fail": 0.35},
    "left_or_right_whitespace_ratio": {"warning": 0.30, "fail": 0.45},
    "left_right_whitespace_imbalance": {"warning": 0.12, "fail": 0.25},
    "top_bottom_balance_abs": {"warning": 0.35, "fail": 0.6},
    "longest_line_width_ratio": {"warning": 0.92, "fail": 0.99},
    "heading_like_line_ratio": {
        "warning_low": 0.02,
        "warning_high": 0.35,
        "fail_high": 0.50,
        "minimum_lines_for_low_warning": 25,
    },
    "isolated_heading_count": {"warning": 3, "fail": 99},
    "page_density_spread": {"warning": 0.25, "fail": 0.45},
    "page_geometry_tolerance_pt": 1.0,
}

_PAPER_SIZES_PT = {
    "A4": (595.275590551, 841.88976378),
    "Letter": (612.0, 792.0),
}

_BULLET_RE = re.compile(
    r"^(?:[•◦▪●○◼■◆◇▸▹→➜]|[-–—])\s*|^(?:\d+[.)]|[一二三四五六七八九十百]+[、.)）])\s*"
)
_PAGE_NUMBER_RE = re.compile(
    r"^(?:(?:page|p\.)\s*)?\d+(?:\s*(?:/|of)\s*\d+)?$",
    re.IGNORECASE,
)
_WHITESPACE_RE = re.compile(r"\s+")
_ASCII_LETTERS_RE = re.compile(r"[A-Za-z]")


class AuditError(RuntimeError):
    """An expected, user-facing audit failure."""


Rect = tuple[float, float, float, float]


def _clean_text(value: Any) -> str:
    return _WHITESPACE_RE.sub(" ", str(value or "")).strip()


def _round(value: float | None, digits: int = 4) -> float | None:
    if value is None or not math.isfinite(value):
        return None
    return round(float(value), digits)


def _bbox(value: Sequence[float] | None) -> Rect | None:
    if value is None or len(value) < 4:
        return None
    try:
        x0, y0, x1, y1 = (float(value[i]) for i in range(4))
    except (TypeError, ValueError):
        return None
    if not all(math.isfinite(item) for item in (x0, y0, x1, y1)):
        return None
    return (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))


def _rect_dict(rect: Rect) -> dict[str, Any]:
    x0, y0, x1, y1 = rect
    return {
        "x0": _round(x0, 2),
        "y0": _round(y0, 2),
        "x1": _round(x1, 2),
        "y1": _round(y1, 2),
        "width": _round(max(0.0, x1 - x0), 2),
        "height": _round(max(0.0, y1 - y0), 2),
    }


def _area(rect: Rect) -> float:
    return max(0.0, rect[2] - rect[0]) * max(0.0, rect[3] - rect[1])


def _clip_rect(rect: Rect, bounds: Rect) -> Rect | None:
    x0 = max(rect[0], bounds[0])
    y0 = max(rect[1], bounds[1])
    x1 = min(rect[2], bounds[2])
    y1 = min(rect[3], bounds[3])
    if x1 <= x0 or y1 <= y0:
        return None
    return (x0, y0, x1, y1)


def _union_area(rectangles: Iterable[Rect], bounds: Rect) -> float:
    """Return the area of a rectangle union, clipped to bounds.

    CV pages contain relatively few text lines, so a coordinate-compressed
    sweep is preferable here to adding another geometry dependency.
    """

    clipped = [item for rect in rectangles if (item := _clip_rect(rect, bounds))]
    if not clipped:
        return 0.0
    x_values = sorted({value for rect in clipped for value in (rect[0], rect[2])})
    total = 0.0
    for left, right in zip(x_values, x_values[1:]):
        if right <= left:
            continue
        intervals = [
            (rect[1], rect[3])
            for rect in clipped
            if rect[0] < right and rect[2] > left
        ]
        if not intervals:
            continue
        intervals.sort()
        covered = 0.0
        start, end = intervals[0]
        for next_start, next_end in intervals[1:]:
            if next_start <= end:
                end = max(end, next_end)
            else:
                covered += max(0.0, end - start)
                start, end = next_start, next_end
        covered += max(0.0, end - start)
        total += (right - left) * covered
    return total


def _split_rect(rect: Rect, y: float) -> tuple[Rect | None, Rect | None]:
    top = (rect[0], rect[1], rect[2], min(rect[3], y)) if rect[1] < y else None
    bottom = (rect[0], max(rect[1], y), rect[2], rect[3]) if rect[3] > y else None
    return (
        top if top and _area(top) > 0 else None,
        bottom if bottom and _area(bottom) > 0 else None,
    )


def _mm(value: float) -> float:
    return value / POINTS_PER_INCH * MM_PER_INCH


def _paper_name(width: float, height: float) -> tuple[str, str]:
    for name, (known_width, known_height) in _PAPER_SIZES_PT.items():
        if abs(width - known_width) <= 2 and abs(height - known_height) <= 2:
            return name, "portrait"
        if abs(width - known_height) <= 2 and abs(height - known_width) <= 2:
            return name, "landscape"
    return "custom", "landscape" if width > height else "portrait"


def _paper_dict(width: float, height: float) -> dict[str, Any]:
    name, orientation = _paper_name(width, height)
    return {
        "name": name,
        "orientation": orientation,
        "width_pt": _round(width, 3),
        "height_pt": _round(height, 3),
        "width_mm": _round(_mm(width), 2),
        "height_mm": _round(_mm(height), 2),
    }


def _font_is_bold(font_name: str) -> bool:
    lowered = font_name.casefold()
    return any(token in lowered for token in ("bold", "semibold", "demi", "black", "heavy"))


def _is_bullet(text: str) -> bool:
    return bool(_BULLET_RE.match(text))


def _is_page_number(text: str) -> bool:
    return bool(_PAGE_NUMBER_RE.match(text.strip()))


def _looks_like_heading(text: str, max_font_size: float, is_bold: bool, median_font_size: float) -> bool:
    """Conservative line-level heading heuristic, not semantic classification."""

    if not text or _is_bullet(text) or _is_page_number(text):
        return False
    if len(text) > 80 or len(text.split()) > 12:
        return False
    if text[-1:] in ".。!?！？；;":
        return False
    if median_font_size <= 0:
        median_font_size = max_font_size or 1.0
    prominent = max_font_size >= median_font_size * 1.12
    bold_structural = is_bold and max_font_size >= median_font_size * 1.02 and len(text) <= 52
    ascii_upper = bool(_ASCII_LETTERS_RE.search(text)) and text.upper() == text
    short_label = len(text) <= 32 and not any(char in text for char in ",，、")
    return prominent or bold_structural or (ascii_upper and short_label)


def _version_for_module(module: Any) -> str | None:
    value = getattr(module, "version", None)
    if callable(value):
        try:
            value = value()
        except Exception:  # pragma: no cover - version metadata is optional
            value = None
    if isinstance(value, (tuple, list)):
        return ".".join(str(item) for item in value if item)
    if value:
        return str(value)
    return None


def _load_pymupdf() -> Any:
    try:
        import pymupdf  # type: ignore

        return pymupdf
    except ImportError:
        try:
            import fitz  # type: ignore

            return fitz
        except ImportError as exc:
            raise AuditError(
                "PyMuPDF is required for PDF visual auditing. "
                "Install it with python3 -m pip install PyMuPDF "
                "or run this command with the cv-builder/rendercv environment."
            ) from exc


def _extract_page(page: Any, page_number: int) -> dict[str, Any]:
    rect_obj = page.rect
    width = float(rect_obj.width)
    height = float(rect_obj.height)
    page_bounds: Rect = (0.0, 0.0, width, height)
    try:
        raw = page.get_text("dict", sort=True)
    except TypeError:  # Older PyMuPDF versions do not expose sort for dict mode.
        raw = page.get_text("dict")

    lines: list[dict[str, Any]] = []
    text_blocks: list[dict[str, Any]] = []
    non_text_block_count = 0
    all_font_sizes: list[float] = []

    for block_index, block in enumerate(raw.get("blocks", [])):
        block_type = block.get("type", 0)
        if block_type != 0:
            non_text_block_count += 1
            continue
        block_rect = _bbox(block.get("bbox"))
        block_lines: list[dict[str, Any]] = []
        block_text_parts: list[str] = []
        for line_index, line in enumerate(block.get("lines", [])):
            spans = line.get("spans", []) or []
            text = _clean_text("".join(str(span.get("text", "")) for span in spans))
            line_rect = _bbox(line.get("bbox"))
            if not text or line_rect is None:
                continue
            font_sizes = []
            fonts = []
            for span in spans:
                try:
                    size = float(span.get("size", 0.0))
                except (TypeError, ValueError):
                    size = 0.0
                if size > 0:
                    font_sizes.append(size)
                    all_font_sizes.append(size)
                fonts.append(str(span.get("font", "")))
            max_font_size = max(font_sizes, default=0.0)
            block_lines.append({
                "text": text,
                "bbox": line_rect,
                "font_sizes": font_sizes,
                "max_font_size": max_font_size,
                "is_bold": any(_font_is_bold(font) for font in fonts),
                "block_index": block_index,
                "line_index_in_block": line_index,
            })
            block_text_parts.append(text)
        if block_rect is None:
            block_rect = _bbox(
                (
                    min((line["bbox"][0] for line in block_lines), default=0.0),
                    min((line["bbox"][1] for line in block_lines), default=0.0),
                    max((line["bbox"][2] for line in block_lines), default=0.0),
                    max((line["bbox"][3] for line in block_lines), default=0.0),
                )
            )
        if block_rect is None or not block_lines:
            continue
        text_blocks.append({
            "block_index": block_index,
            "bbox": block_rect,
            "line_count": len(block_lines),
            "char_count": sum(len(line["text"]) for line in block_lines),
            "text_preview": _clean_text(" ".join(block_text_parts))[:240],
        })
        lines.extend(block_lines)

    # Sort by page position to make the heading heuristic reproducible. This
    # is not a semantic reading-order reconstruction for arbitrary columns.
    lines.sort(key=lambda item: (item["bbox"][1], item["bbox"][0], item["block_index"]))
    median_font_size = statistics.median(all_font_sizes) if all_font_sizes else 0.0
    line_rects = [line["bbox"] for line in lines]

    heading_like_lines: list[dict[str, Any]] = []
    for line_index, line in enumerate(lines):
        text = line["text"]
        heading_like = _looks_like_heading(
            text,
            line["max_font_size"],
            line["is_bold"],
            median_font_size,
        )
        line["heading_like"] = heading_like
        line["is_bullet"] = _is_bullet(text)
        line["line_index"] = line_index
        if heading_like:
            heading_like_lines.append(line)

    isolated_headings: list[dict[str, Any]] = []
    for heading in heading_like_lines:
        line_index = heading["line_index"]
        next_line = lines[line_index + 1] if line_index + 1 < len(lines) else None
        reason: str | None = None
        if next_line is None:
            reason = "at_page_end"
        else:
            gap = max(0.0, next_line["bbox"][1] - heading["bbox"][3])
            next_is_heading = bool(next_line.get("heading_like"))
            expected_line_height = max(1.0, heading["bbox"][3] - heading["bbox"][1])
            if next_is_heading:
                reason = "followed_by_heading_like_line"
            elif gap > max(24.0, expected_line_height * 2.5):
                reason = "large_gap_before_next_line"
        if reason:
            isolated_headings.append({
                "line_index": line_index,
                "text": heading["text"][:240],
                "bbox": heading["bbox"],
                "reason": reason,
            })

    if line_rects:
        min_x = min(rect[0] for rect in line_rects)
        min_y = min(rect[1] for rect in line_rects)
        max_x = max(rect[2] for rect in line_rects)
        max_y = max(rect[3] for rect in line_rects)
        content_bounds: Rect = (
            max(0.0, min_x),
            max(0.0, min_y),
            min(width, max_x),
            min(height, max_y),
        )
        content_union_area = _union_area(line_rects, page_bounds)
        content_bounds_area = _area(content_bounds)
        page_area = width * height
        top_rects: list[Rect] = []
        bottom_rects: list[Rect] = []
        midpoint = height / 2.0
        weighted_y = 0.0
        weighted_area = 0.0
        for rect in line_rects:
            top, bottom = _split_rect(rect, midpoint)
            if top:
                top_rects.append(top)
            if bottom:
                bottom_rects.append(bottom)
            rect_area = _area(rect)
            weighted_y += ((rect[1] + rect[3]) / 2.0) * rect_area
            weighted_area += rect_area
        top_area = _union_area(top_rects, page_bounds)
        bottom_area = _union_area(bottom_rects, page_bounds)
        half_area = top_area + bottom_area
        top_share = top_area / half_area if half_area else None
        bottom_share = bottom_area / half_area if half_area else None
        top_bottom_balance = (top_area - bottom_area) / half_area if half_area else None
        content_centroid_y_ratio = (
            (weighted_y / weighted_area) / height if weighted_area and height else None
        )
        left_whitespace = min_x / width if width else None
        right_whitespace = (width - max_x) / width if width else None
        top_whitespace = min_y / height if height else None
        bottom_whitespace = (height - max_y) / height if height else None
        effective_occupancy = content_union_area / page_area if page_area else None
        bounds_occupancy = content_bounds_area / page_area if page_area else None
        white_space = {
            "top_ratio": _round(top_whitespace),
            "bottom_ratio": _round(bottom_whitespace),
            "left_ratio": _round(left_whitespace),
            "right_ratio": _round(right_whitespace),
            "top_pt": _round(min_y, 2),
            "bottom_pt": _round(height - max_y, 2),
            "left_pt": _round(min_x, 2),
            "right_pt": _round(width - max_x, 2),
        }
        top_bottom = {
            "top_content_share": _round(top_share),
            "bottom_content_share": _round(bottom_share),
            "balance": _round(top_bottom_balance),
            "centroid_y_ratio": _round(content_centroid_y_ratio),
            "interpretation": "positive balance means more line-box area in the top half",
        }
    else:
        content_bounds = None
        content_union_area = 0.0
        content_bounds_area = 0.0
        effective_occupancy = None
        bounds_occupancy = None
        white_space = None
        top_bottom = None

    line_metrics: list[dict[str, Any]] = []
    for line in lines:
        rect = line["bbox"]
        line_metrics.append({
            "line_index": line["line_index"],
            "bbox": rect,
            "width_pt": max(0.0, rect[2] - rect[0]),
            "width_ratio": max(0.0, rect[2] - rect[0]) / width if width else None,
            "char_count": len(line["text"]),
            "is_bullet": line["is_bullet"],
            "heading_like": line["heading_like"],
            "max_font_size_pt": line["max_font_size"],
            "is_bold": line["is_bold"],
            "text": line["text"],
        })
    longest_line = max(line_metrics, key=lambda item: item["width_pt"], default=None)
    heading_count = sum(1 for line in lines if line.get("heading_like"))
    line_count = len(lines)
    heading_ratio = heading_count / line_count if line_count else None

    block_output = []
    for block in text_blocks:
        block_output.append({
            "block_index": block["block_index"],
            "bbox": _rect_dict(block["bbox"]),
            "line_count": block["line_count"],
            "char_count": block["char_count"],
            "text_preview": block["text_preview"],
        })

    return {
        "page_number": page_number,
        "paper": _paper_dict(width, height),
        "text_block_count": len(text_blocks),
        "text_block_bounding_boxes": [item["bbox"] for item in block_output],
        "text_blocks": block_output,
        "non_text_block_count": non_text_block_count,
        "line_count": line_count,
        "text_characters": sum(len(line["text"]) for line in lines),
        "metrics": {
            "effective_content_occupancy": _round(effective_occupancy),
            "content_bounds_occupancy": _round(bounds_occupancy),
            "content_union_area_pt2": _round(content_union_area, 2),
            "content_bounds": _rect_dict(content_bounds) if content_bounds else None,
            "white_space": white_space,
            "top_bottom_balance": top_bottom,
            "longest_line_width_pt": _round(longest_line["width_pt"], 2) if longest_line else None,
            "longest_line_width_ratio": _round(longest_line["width_ratio"]) if longest_line else None,
            "longest_line": {
                "line_index": longest_line["line_index"],
                "text": longest_line["text"][:240],
                "bbox": _rect_dict(longest_line["bbox"]),
            } if longest_line else None,
            "heading_like_line_count": heading_count,
            "heading_like_line_ratio": _round(heading_ratio),
            "isolated_heading_count": len(isolated_headings),
            "isolated_headings": [
                {
                    "line_index": item["line_index"],
                    "text": item["text"],
                    "bbox": _rect_dict(item["bbox"]),
                    "reason": item["reason"],
                }
                for item in isolated_headings
            ],
        },
        # Kept for transparent debugging of the heuristic. It is not used as
        # a visual score and can be omitted by downstream consumers if needed.
        "line_proxies": line_metrics,
    }


def _finding(
    severity: str,
    code: str,
    message: str,
    *,
    page: int | None = None,
    observed: Any = None,
    threshold: Any = None,
    metric: str | None = None,
) -> dict[str, Any]:
    return {
        "severity": severity,
        "code": code,
        "message": message,
        "page": page,
        "metric": metric,
        "observed": observed,
        "threshold": threshold,
        "proxy_only": True,
    }


def _add_page_findings(page: dict[str, Any], findings: list[dict[str, Any]]) -> None:
    number = page["page_number"]
    metrics = page["metrics"]
    if page["line_count"] == 0:
        findings.append(_finding(
            "fail",
            "EMPTY_TEXT_PAGE",
            "The page has no extractable text lines; this audit cannot assess its visual content.",
            page=number,
        ))
        return

    occupancy = metrics["effective_content_occupancy"]
    if occupancy is not None:
        if occupancy <= THRESHOLDS["effective_content_occupancy"]["fail_low"]:
            findings.append(_finding(
                "fail", "CONTENT_OCCUPANCY_VERY_LOW",
                "Line-box occupancy is extremely low; the page may contain excessive unused space or missing content.",
                page=number, observed=occupancy,
                threshold=THRESHOLDS["effective_content_occupancy"]["fail_low"],
                metric="effective_content_occupancy",
            ))
        elif occupancy <= THRESHOLDS["effective_content_occupancy"]["warning_low"]:
            findings.append(_finding(
                "warning", "CONTENT_OCCUPANCY_LOW",
                "Line-box occupancy is low; inspect page balance and intentional editorial whitespace.",
                page=number, observed=occupancy,
                threshold=THRESHOLDS["effective_content_occupancy"]["warning_low"],
                metric="effective_content_occupancy",
            ))
        elif occupancy >= THRESHOLDS["effective_content_occupancy"]["fail_high"]:
            findings.append(_finding(
                "fail", "CONTENT_OCCUPANCY_VERY_HIGH",
                "Line-box occupancy is extremely high; the page may be overcrowded or using unsafe density.",
                page=number, observed=occupancy,
                threshold=THRESHOLDS["effective_content_occupancy"]["fail_high"],
                metric="effective_content_occupancy",
            ))
        elif occupancy >= THRESHOLDS["effective_content_occupancy"]["warning_high"]:
            findings.append(_finding(
                "warning", "CONTENT_OCCUPANCY_HIGH",
                "Line-box occupancy is high; inspect readability and crowding at normal reading size.",
                page=number, observed=occupancy,
                threshold=THRESHOLDS["effective_content_occupancy"]["warning_high"],
                metric="effective_content_occupancy",
            ))

    whitespace = metrics["white_space"] or {}
    for side in ("top", "bottom"):
        value = whitespace.get(f"{side}_ratio")
        if value is None:
            continue
        limits = THRESHOLDS[f"{side}_whitespace_ratio"]
        severity = "fail" if value >= limits["fail"] else "warning" if value >= limits["warning"] else None
        if severity:
            findings.append(_finding(
                severity,
                f"{side.upper()}_WHITESPACE_HIGH",
                f"{side.capitalize()} whitespace is high relative to the page; this is a balance proxy, not an aesthetic verdict.",
                page=number, observed=value, threshold=limits[severity],
                metric=f"white_space.{side}_ratio",
            ))

    left = whitespace.get("left_ratio")
    right = whitespace.get("right_ratio")
    if left is not None and right is not None:
        for side, value in (("left", left), ("right", right)):
            limits = THRESHOLDS["left_or_right_whitespace_ratio"]
            severity = "fail" if value >= limits["fail"] else "warning" if value >= limits["warning"] else None
            if severity:
                findings.append(_finding(
                    severity,
                    f"{side.upper()}_WHITESPACE_HIGH",
                    f"{side.capitalize()} whitespace is high relative to the page; narrow text measures can be intentional in editorial layouts.",
                    page=number, observed=value, threshold=limits[severity],
                    metric=f"white_space.{side}_ratio",
                ))
        imbalance = abs(left - right)
        limits = THRESHOLDS["left_right_whitespace_imbalance"]
        severity = "fail" if imbalance >= limits["fail"] else "warning" if imbalance >= limits["warning"] else None
        if severity:
            findings.append(_finding(
                severity,
                "LEFT_RIGHT_WHITESPACE_IMBALANCE",
                "Left and right outer whitespace differ materially; inspect alignment and page centering.",
                page=number, observed=imbalance, threshold=limits[severity],
                metric="white_space.left_right_imbalance",
            ))

    top_bottom = metrics["top_bottom_balance"] or {}
    balance = top_bottom.get("balance")
    if balance is not None:
        absolute_balance = abs(balance)
        limits = THRESHOLDS["top_bottom_balance_abs"]
        severity = "fail" if absolute_balance >= limits["fail"] else "warning" if absolute_balance >= limits["warning"] else None
        if severity:
            direction = "top-heavy" if balance > 0 else "bottom-heavy"
            findings.append(_finding(
                severity,
                "TOP_BOTTOM_IMBALANCE",
                f"Text line-box area is {direction}; inspect the page as a composition rather than treating this as a score.",
                page=number, observed=balance, threshold=limits[severity],
                metric="top_bottom_balance.balance",
            ))

    longest_ratio = metrics.get("longest_line_width_ratio")
    if longest_ratio is not None:
        limits = THRESHOLDS["longest_line_width_ratio"]
        severity = "fail" if longest_ratio >= limits["fail"] else "warning" if longest_ratio >= limits["warning"] else None
        if severity:
            findings.append(_finding(
                severity,
                "LONGEST_LINE_WIDE",
                "The longest extracted text line spans a large share of the page width; inspect measure and scanability.",
                page=number, observed=longest_ratio, threshold=limits[severity],
                metric="longest_line_width_ratio",
            ))

    heading_ratio = metrics.get("heading_like_line_ratio")
    heading_limits = THRESHOLDS["heading_like_line_ratio"]
    if heading_ratio is not None:
        if heading_ratio >= heading_limits["fail_high"]:
            findings.append(_finding(
                "fail", "HEADING_LIKE_RATIO_VERY_HIGH",
                "The heuristic classifies an unusually large share of lines as heading-like; check for weak hierarchy or false positives.",
                page=number, observed=heading_ratio, threshold=heading_limits["fail_high"],
                metric="heading_like_line_ratio",
            ))
        elif heading_ratio >= heading_limits["warning_high"]:
            findings.append(_finding(
                "warning", "HEADING_LIKE_RATIO_HIGH",
                "The heuristic classifies many lines as heading-like; inspect hierarchy and the heuristic's false-positive risk.",
                page=number, observed=heading_ratio, threshold=heading_limits["warning_high"],
                metric="heading_like_line_ratio",
            ))
        elif (
            page["line_count"] >= heading_limits["minimum_lines_for_low_warning"]
            and heading_ratio < heading_limits["warning_low"]
        ):
            findings.append(_finding(
                "warning", "HEADING_LIKE_RATIO_LOW",
                "The heuristic found very few heading-like lines on a text-rich page; inspect whether section hierarchy is extractable.",
                page=number, observed=heading_ratio, threshold=heading_limits["warning_low"],
                metric="heading_like_line_ratio",
            ))

    isolated_count = metrics.get("isolated_heading_count", 0)
    isolated_limits = THRESHOLDS["isolated_heading_count"]
    if isolated_count >= isolated_limits["fail"]:
        findings.append(_finding(
            "fail", "ISOLATED_HEADINGS_MANY",
            "Several heading-like lines appear to lack nearby following content; inspect page breaks and section grouping.",
            page=number, observed=isolated_count, threshold=isolated_limits["fail"],
            metric="isolated_heading_count",
        ))
    elif isolated_count >= isolated_limits["warning"]:
        findings.append(_finding(
            "warning", "ISOLATED_HEADING",
            "At least one heading-like line appears isolated from following content; this is a page-break heuristic.",
            page=number, observed=isolated_count, threshold=isolated_limits["warning"],
            metric="isolated_heading_count",
        ))


def audit_pdf(pdf_path: Path) -> dict[str, Any]:
    if not pdf_path.exists():
        raise AuditError(f"PDF does not exist: {pdf_path}")
    if not pdf_path.is_file():
        raise AuditError(f"Input path is not a file: {pdf_path}")

    fitz = _load_pymupdf()
    try:
        document = fitz.open(str(pdf_path))
    except Exception as exc:
        raise AuditError(f"Could not open PDF with PyMuPDF: {exc}") from exc

    pages: list[dict[str, Any]] = []
    findings: list[dict[str, Any]] = []
    try:
        for index in range(len(document)):
            page = _extract_page(document[index], index + 1)
            pages.append(page)
            _add_page_findings(page, findings)
    finally:
        document.close()

    papers = [page["paper"] for page in pages]
    if not pages:
        findings.append(_finding(
            "fail",
            "EMPTY_DOCUMENT",
            "The PDF contains no pages.",
        ))

    geometry_inconsistent = False
    if papers:
        reference = papers[0]
        tolerance = THRESHOLDS["page_geometry_tolerance_pt"]
        geometry_inconsistent = any(
            abs(page["paper"]["width_pt"] - reference["width_pt"]) > tolerance
            or abs(page["paper"]["height_pt"] - reference["height_pt"]) > tolerance
            for page in pages[1:]
        )
    if geometry_inconsistent:
        findings.append(_finding(
            "fail",
            "PAGE_GEOMETRY_INCONSISTENT",
            "Pages do not share a consistent paper geometry within the configured tolerance.",
            observed=[page["paper"] for page in papers],
            threshold=THRESHOLDS["page_geometry_tolerance_pt"],
            metric="paper.width_pt/height_pt",
        ))

    occupancies = [
        page["metrics"]["effective_content_occupancy"]
        for page in pages
        if page["metrics"]["effective_content_occupancy"] is not None
    ]
    if occupancies:
        density_min = min(occupancies)
        density_max = max(occupancies)
        density_mean = statistics.mean(occupancies)
        density_spread = density_max - density_min
        density_ratio = density_max / density_min if density_min > 0 else None
        limits = THRESHOLDS["page_density_spread"]
        severity = "fail" if density_spread >= limits["fail"] else "warning" if density_spread >= limits["warning"] else None
        if severity and len(occupancies) > 1:
            findings.append(_finding(
                severity,
                "PAGE_DENSITY_DIFFERENCE",
                "Page line-box occupancy differs materially between pages; inspect page sequence and continuation balance.",
                observed=density_spread,
                threshold=limits[severity],
                metric="page_density_difference",
            ))
    else:
        density_min = density_max = density_mean = density_spread = density_ratio = None

    fail_count = sum(1 for item in findings if item["severity"] == "fail")
    warning_count = sum(1 for item in findings if item["severity"] == "warning")
    status = "fail" if fail_count else "warning" if warning_count else "pass"
    text_characters = sum(page["text_characters"] for page in pages)
    return {
        "tool": TOOL_NAME,
        "version": TOOL_VERSION,
        "status": status,
        "input": {
            "pdf": str(pdf_path.resolve()),
            "bytes": pdf_path.stat().st_size,
            "read_only": True,
        },
        "dependencies": {
            "PyMuPDF": {
                "available": True,
                "version": _version_for_module(fitz),
            },
        },
        "document": {
            "pages": len(pages),
            "paper": papers[0] if papers else None,
            "paper_names": sorted({paper["name"] for paper in papers}),
            "page_geometry_consistent": not geometry_inconsistent,
            "text_characters": text_characters,
        },
        "pages": pages,
        "aggregate": {
            "page_density_difference": _round(density_spread),
            "page_density_ratio": _round(density_ratio),
            "density_min": _round(density_min),
            "density_max": _round(density_max),
            "density_mean": _round(density_mean),
            "pages_with_extractable_text": sum(1 for page in pages if page["line_count"]),
        },
        "thresholds": THRESHOLDS,
        "findings": findings,
        "summary": {
            "fail_count": fail_count,
            "warning_count": warning_count,
            "note": "Findings are geometric/text-extraction proxies, not a substitute for human visual review.",
        },
        "limitations": [
            "Text bounding boxes approximate occupied content; they do not measure actual glyph ink or perceived visual weight.",
            "Heading detection is heuristic and can misclassify names, bold role lines, contact lines, or labels.",
            "Whitespace and density thresholds are diagnostic defaults, not universal aesthetic rules.",
            "This audit does not assess colour, contrast, font quality, CJK optical alignment, semantics, ATS parsing, or human reading experience.",
            "Image-only or outlined-text content cannot be fully assessed from extractable text geometry.",
        ],
    }


def _error_payload(message: str, *, error_type: str = "audit_error") -> dict[str, Any]:
    return {
        "tool": TOOL_NAME,
        "version": TOOL_VERSION,
        "status": "error",
        "error": {
            "type": error_type,
            "message": message,
        },
        "summary": {
            "note": "No PDF audit result was produced.",
        },
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path, help="PDF file to audit; it is opened read-only")
    parser.add_argument(
        "--json",
        action="store_true",
        help="Explicitly request JSON output (JSON is the default output format)",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Return exit code 1 for warnings as well as fail findings",
    )
    args = parser.parse_args(argv)

    try:
        result = audit_pdf(args.pdf)
    except AuditError as exc:
        result = _error_payload(str(exc))
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 2
    except Exception as exc:  # Keep CLI failures clear without a traceback by default.
        result = _error_payload(f"Unexpected audit error: {exc}", error_type="unexpected_error")
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 2

    warnings = int(result["summary"]["warning_count"])
    failures = int(result["summary"]["fail_count"])
    exit_code = 1 if failures or (args.strict and warnings) else 0
    result["execution"] = {
        "strict": bool(args.strict),
        "json": True,
        "exit_code": exit_code,
        "strict_policy": "warnings become non-zero only with --strict; fail findings are always non-zero",
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
