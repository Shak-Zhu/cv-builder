# Fonts

The visual renderer loads fonts only from this directory and ignores system
fonts, so a PDF looks the same on every machine. Download them once:

    python3 scripts/fetch_fonts.py

| Family | Use | Source |
|---|---|---|
| Source Serif 4 | Latin text in the classic family | https://github.com/adobe-fonts/source-serif |
| Source Sans 3 | Latin text in the modern and sidebar families | https://github.com/adobe-fonts/source-sans |
| Noto Serif SC / TC | Simplified / Traditional Chinese in classic | https://github.com/notofonts/noto-cjk |
| Noto Sans SC / TC | Simplified / Traditional Chinese in modern and sidebar | https://github.com/notofonts/noto-cjk |

Source Serif and Source Sans were designed alongside Source Han (released by
Google as Noto CJK), so Latin and Chinese text share stroke weight and
proportions. Simplified and Traditional editions use separate SC and TC fonts
because their glyph forms differ.

All files are under the SIL Open Font License 1.1. The licence texts are
downloaded with the fonts (OFL-*.md, OFL-*.txt). The font binaries are not
committed to the repository because the Chinese faces are large.

