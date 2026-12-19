#!/usr/bin/env python3
"""Download the open-source fonts used by the visual CV families.

All fonts are licensed under the SIL Open Font License 1.1. They are not
committed to the repository because the Chinese faces are large; run this
script once and the renderer finds them in fonts/.

    python3 scripts/fetch_fonts.py

The Latin and Chinese faces come from matched families, so English and
Chinese editions of the same layout share one visual voice:

- Source Serif 4 pairs with Noto Serif CJK (Source Han Serif).
- Source Sans 3 pairs with Noto Sans CJK (Source Han Sans).
"""

from __future__ import annotations

import argparse
import sys
import urllib.request
from pathlib import Path

FONTS_DIR = Path(__file__).resolve().parents[1] / "fonts"
SERIF = "https://github.com/adobe-fonts/source-serif/raw/release/TTF/"
SANS = "https://github.com/adobe-fonts/source-sans/raw/release/TTF/"
CJK = "https://github.com/notofonts/noto-cjk/raw/main/"

FILES = {
    "SourceSerif4-Regular.ttf": SERIF + "SourceSerif4-Regular.ttf",
    "SourceSerif4-It.ttf": SERIF + "SourceSerif4-It.ttf",
    "SourceSerif4-Semibold.ttf": SERIF + "SourceSerif4-Semibold.ttf",
    "SourceSerif4-SemiboldIt.ttf": SERIF + "SourceSerif4-SemiboldIt.ttf",
    "SourceSerif4-Bold.ttf": SERIF + "SourceSerif4-Bold.ttf",
    "SourceSans3-Regular.ttf": SANS + "SourceSans3-Regular.ttf",
    "SourceSans3-It.ttf": SANS + "SourceSans3-It.ttf",
    "SourceSans3-Semibold.ttf": SANS + "SourceSans3-Semibold.ttf",
    "SourceSans3-Bold.ttf": SANS + "SourceSans3-Bold.ttf",
    "NotoSansSC-Regular.otf": CJK + "Sans/SubsetOTF/SC/NotoSansSC-Regular.otf",
    "NotoSansSC-Bold.otf": CJK + "Sans/SubsetOTF/SC/NotoSansSC-Bold.otf",
    "NotoSansTC-Regular.otf": CJK + "Sans/SubsetOTF/TC/NotoSansTC-Regular.otf",
    "NotoSansTC-Bold.otf": CJK + "Sans/SubsetOTF/TC/NotoSansTC-Bold.otf",
    "NotoSerifSC-Regular.otf": CJK + "Serif/SubsetOTF/SC/NotoSerifSC-Regular.otf",
    "NotoSerifSC-Bold.otf": CJK + "Serif/SubsetOTF/SC/NotoSerifSC-Bold.otf",
    "NotoSerifTC-Regular.otf": CJK + "Serif/SubsetOTF/TC/NotoSerifTC-Regular.otf",
    "NotoSerifTC-Bold.otf": CJK + "Serif/SubsetOTF/TC/NotoSerifTC-Bold.otf",
    "OFL-SourceSerif.md": "https://github.com/adobe-fonts/source-serif/raw/release/LICENSE.md",
    "OFL-SourceSans.md": "https://github.com/adobe-fonts/source-sans/raw/release/LICENSE.md",
    "OFL-NotoCJK.txt": CJK + "Sans/LICENSE",
}


def missing() -> list[str]:
    return [name for name in FILES if not (FONTS_DIR / name).is_file() or (FONTS_DIR / name).stat().st_size == 0]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="Only report missing files; exit 1 if any are missing")
    args = parser.parse_args()
    todo = missing()
    if args.check:
        for name in todo:
            print(f"missing: {name}")
        return 1 if todo else 0
    FONTS_DIR.mkdir(parents=True, exist_ok=True)
    for name in todo:
        target = FONTS_DIR / name
        print(f"downloading {name}", flush=True)
        try:
            with urllib.request.urlopen(FILES[name], timeout=300) as response:
                target.write_bytes(response.read())
        except OSError as exc:
            print(f"ERROR: could not download {name}: {exc}", file=sys.stderr)
            return 1
    print(f"fonts ready in {FONTS_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

