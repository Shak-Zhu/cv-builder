# cv-builder

A Codex / Claude-style agent skill that builds CVs in English, Simplified
Chinese and Traditional Chinese from one evidence-backed profile, and renders
them as well-typeset PDFs.

It is built around three ideas:

- **Facts stay true.** Every line on the page traces to a profile entry with
  evidence. The skill never invents a title, date, metric or award, and it
  never drops a fact silently to make a page fit.
- **Languages are separate decisions.** Chat language, CV language, target
  market and application channel are resolved independently. Chinese and
  English editions are separate documents. Simplified and Traditional
  editions are separate too, with their own text and their own fonts.
- **Layouts are designed, then measured.** Three visual families were built
  after studying well-regarded public CVs, and each rendered PDF is checked
  against that reference range.

## Samples

All samples are rendered from the fictional profile in
fixtures/showcase-profile.json.

| | English | 简体中文 | 繁體中文 |
|---|---|---|---|
| classic | [<img src="samples/classic-en-GB.png" width="230">](samples/classic-en-GB.pdf) | [<img src="samples/classic-zh-Hans.png" width="230">](samples/classic-zh-Hans.pdf) | [<img src="samples/classic-zh-Hant.png" width="230">](samples/classic-zh-Hant.pdf) |
| modern | [<img src="samples/modern-en-GB.png" width="230">](samples/modern-en-GB.pdf) | [<img src="samples/modern-zh-Hans.png" width="230">](samples/modern-zh-Hans.pdf) | [<img src="samples/modern-zh-Hant.png" width="230">](samples/modern-zh-Hant.pdf) |
| sidebar | [<img src="samples/sidebar-en-GB.png" width="230">](samples/sidebar-en-GB.pdf) | [<img src="samples/sidebar-zh-Hans.png" width="230">](samples/sidebar-zh-Hans.pdf) | [<img src="samples/sidebar-zh-Hant.png" width="230">](samples/sidebar-zh-Hant.pdf) |

| Family | Layout | Type system | Use |
|---|---|---|---|
| classic | single column, hairline section rules | Source Serif 4 + Noto Serif SC/TC | ATS portals, formal applications |
| modern | centred masthead, one accent colour, evidence-backed metrics row | Source Sans 3 + Noto Sans SC/TC | referrals, direct recruiters |
| sidebar | tinted left panel for education, skills, certificates, languages | Source Sans 3 + Noto Sans SC/TC | direct sharing (send classic to portals) |

Each family has several palettes. The palette is picked from the profile ID
with a stable hash, so different people get different colours and the same
person always gets the same ones.

## Quick start

Requirements: Python 3.10+, and the Typst Python binding. The simplest way to
get Typst is to install RenderCV, which bundles it:

    uv tool install "rendercv[full]==2.8"
    pip install -r requirements.txt

Then:

    python3 scripts/fetch_fonts.py          # one time, about 70 MB of OFL fonts
    python3 scripts/validate_profile.py fixtures/showcase-profile.json
    python3 scripts/render_family.py fixtures/showcase-profile.json \
        --locale zh-Hans --family classic --output cv-zh.pdf
    python3 scripts/run_regression.py --render

If the typst module is not importable from your Python, run the scripts with
the interpreter inside the RenderCV tool environment, for example
~/.local/share/uv/tools/rendercv/bin/python.

## Using it as a skill

Copy this folder into your agent's skills directory (for Codex,
~/.codex/skills/cv-builder). SKILL.md tells the agent how to run intake
for an empty request, polish an existing CV, or tailor one to a job
description, and which scripts to call at each step.

## What the checks cover

- schema and evidence links for profiles, jobs and build requests
- number and fact parity between English and Chinese editions
- market, channel, paper and personal-field policy (mainland China, UK, US,
  Europe, ATS portals, Chinese platforms, academic and federal channels)
- PDF text extraction, page geometry, font embedding and Unicode maps
- a layout audit for page fill, bottom whitespace and balance, calibrated
  against Awesome-CV, Deedy-Resume, sb2nov/resume and Jake's resume
- Simplified and Traditional editions that do not mix scripts

The layout audit measures geometry. It cannot judge taste, so always look at
the PDF.

## Credits

Layout ideas come from
[Awesome-CV](https://github.com/posquit0/Awesome-CV),
[Deedy-Resume](https://github.com/deedy/Deedy-Resume),
[AltaCV](https://github.com/liantze/AltaCV),
[sb2nov/resume](https://github.com/sb2nov/resume),
[Jake's resume](https://github.com/jakegut/resume),
[billryan/resume](https://github.com/billryan/resume) and Matthew Butterick's
[Practical Typography](https://practicaltypography.com/resumes.html).
RenderCV and Typst do the rendering. Fonts are
[Source Serif](https://github.com/adobe-fonts/source-serif),
[Source Sans](https://github.com/adobe-fonts/source-sans) and
[Noto CJK](https://github.com/notofonts/noto-cjk), all under the SIL Open
Font License.

## License

Code and documentation: MIT (see LICENSE). Fonts: SIL Open Font License 1.1,
downloaded separately by scripts/fetch_fonts.py.

