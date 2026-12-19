---
name: cv-builder
description: >-
  Build evidence-backed CVs in English, Simplified Chinese or Traditional
  Chinese from one canonical profile. Handles cold-start intake, polishing an
  existing CV and tailoring to a job description without inventing claims;
  renders ATS-safe and designed PDFs (classic, modern, sidebar) with matched
  Latin and Chinese typefaces; verifies schema, locale parity, PDF text,
  fonts and layout.
license: MIT
metadata:
  version: "3.0"
  author: Shak-Zhu
  languages: en-GB, en-US, zh-Hans, zh-Hant
---

# CV Builder

One source of truth, several editions. The skill keeps facts, evidence,
translation, job matching, layout and PDF verification separate, so a polished
PDF never says more than the user can support.

## Rules that always apply

1. Never invent an employer, title, date, metric, award, certification, scope,
   skill level or responsibility.
2. Keep team recognition distinct from personal recognition.
3. A job description lists requirements. It is not evidence about the candidate.
4. Chinese and English editions share the same fact and achievement IDs, dates
   and numbers.
5. Keep confirmed, provisional, historical, needs_review and unknown claims
   distinct. needs_review and unknown never appear in a normal edition.
6. Report missing tools, dropped fields, unverified claims and untested output.
   A generated PDF is not proof of ATS compatibility.
7. Do not upload private CV data to an external service without consent.

Policy detail is in references/claim-policy.md and references/ats-policy.md.

## Languages: four separate decisions

Resolve chat language, CV output language, target-market language and
channel language independently. A Chinese conversation may need an English
CV, and an English conversation may need Chinese or both.

- If the output language is not stated, ask. Do not default to bilingual.
- If both are requested, produce two separate editions (one English, one
  Chinese) from the same facts. Do not produce a line-by-line bilingual PDF
  unless explicitly asked.
- Simplified (zh-Hans) and Traditional (zh-Hant) are different editions with
  different text and different fonts. A zh-Hant edition fails if any field
  lacks Traditional text. It never falls back to Simplified.

## Intake

Read references/intake-and-cold-start.md before the first question. Detect
the material state first, then ask at most four questions:

- nothing or a few facts: progressive from-scratch interview
- a partial CV: fill only the gaps
- a complete CV: audit, then ask only what blocks a correct result
- a CV plus a job description: evidence-led tailoring
- wording locked by the user: change layout and typography only

Record the decisions in a build request (schema/cv-build-request.schema.json)
and check it with python3 scripts/validate_request.py request.json.

## Workflow

1. **Profile.** Build the canonical profile (schema/cv-profile.schema.json)
   with stable IDs, localized text, ISO-like dates, evidence records and
   metrics linked to evidence. Run python3 scripts/validate_profile.py profile.json.
2. **Job ledger** (when a JD exists). Use schema/job-profile.schema.json, then
   run python3 scripts/match_job.py profile.json job.json. The result is
   evidenced, unverified or gap. It is not a hiring score.
3. **Locale parity.** Run python3 scripts/compare_locales.py profile.json
   --locales en-GB zh-Hans (and zh-Hant when needed). It flags missing
   translations and number mismatches. Tone and terminology still need a
   human read.
4. **Variant.** Run python3 scripts/resolve_variant.py request.json --json to
   resolve market, channel, paper, page count and personal-field policy
   (photo, birth date, address, nationality, salary, references). Vacancy
   and channel rules override market defaults.
5. **Render.** Run python3 scripts/fetch_fonts.py once, then render the
   edition with scripts/render_family.py (see below). For a RenderCV YAML
   edition, run python3 scripts/render_cv.py profile.json --locale en-GB
   --output cv.yaml.
6. **Verify.** Run python3 scripts/validate_pdf.py cv.pdf --max-pages 2 and
   python3 scripts/visual_audit.py cv.pdf --json. Then open the PDF and look
   at it. The audit measures page fill and balance. It cannot judge taste.
7. **Hand off.** State the profile and variant, family and palette, files
   produced, checks run, JD coverage, omitted claims and known limits.

## Visual families

scripts/render_family.py renders three families defined in
presets/visual-families.json. Each family uses one matched type system, so
the English and Chinese editions read as the same document:

| Family | Layout | Type system | Use |
|---|---|---|---|
| classic | single column, hairline section rules, role and date on one line | Source Serif 4 with Noto Serif SC/TC | ATS portals and formal applications |
| modern | centred masthead, one accent colour, row of evidence-backed metrics | Source Sans 3 with Noto Sans SC/TC | referrals and direct recruiters |
| sidebar | tinted left panel for education, skills, certificates, languages | Source Sans 3 with Noto Sans SC/TC | direct sharing; also send a classic edition for portals |

    python3 scripts/render_family.py profile.json --locale zh-Hans --family classic --output cv-zh.pdf
    python3 scripts/render_family.py profile.json --locale en-GB --family sidebar --palette lagoon --output cv-en.pdf

- The palette is chosen from profile_id with a stable hash, so different
  people get different colours and the same person always gets the same
  ones. --palette overrides the choice.
- Fonts load only from fonts/, never from the system, so output is identical
  on every machine.
- The renderer picks the loosest spacing that fits the page count. It never
  drops facts to fit. If one page is required and the content still
  overflows at the tightest readable spacing, it reports a fit conflict.
- The legacy design names application, professional-brief and editorial map
  to classic, modern and sidebar. render_cv.py --backend visual uses the
  same renderer.

references/visual-design-discovery.md records the reference CVs that were
studied and measured, and the market defaults (China, UK, US) behind each rule.

## Content

Prefer action, scope, method and a measurable or observable result. Use a
metric only when it has evidence. Without one, describe a verifiable
deliverable, decision or mechanism. Do not turn 参与 into owned, 团队获奖 into
个人获奖, 规划中 into delivered, or a JD keyword into a claim.

JSON Resume is an export format only. Run python3 scripts/export_jsonresume.py
profile.json --locale en-GB --output resume.json. It reports the fields that
cannot be represented.

## Regression

    python3 scripts/run_regression.py --render

This validates the schemas, locale parity, variant routing and RenderCV YAML.
It renders all three families in English, Simplified and Traditional Chinese,
gates each PDF on the layout audit, and checks that Simplified and Traditional
editions do not mix scripts. It also renders the legacy design names through
render_cv.py.

## Layout of this skill

    cv-builder/
    ├── SKILL.md
    ├── fixtures/        sample profiles, job and build requests (fictional)
    ├── fonts/           OFL fonts, downloaded by scripts/fetch_fonts.py
    ├── presets/         markets, locales, visual families
    ├── references/      intake, claim, ATS and visual design notes
    ├── schema/          profile, job and build request schemas
    ├── scripts/         validators, resolvers, renderers, audits
    └── templates/       cv-families.typ

