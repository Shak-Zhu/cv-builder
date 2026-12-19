# Intake and cold-start strategy

The skill must adapt to the amount of material the user provides. A user who
says “write me a CV” from an empty chat needs a short, progressive interview. A
user who pastes a complete CV needs an audit and a small number of targeted
questions, not a second full interview.

## Routing state

Resolve these independently:

- input mode: from scratch, polish/rebuild, hybrid, or job tailoring
- conversation language: Simplified Chinese, English, or mixed
- output language: Chinese, English, or both
- target market: mainland China, UK, US, Europe/international, or unspecified
- application channel: ATS portal, direct recruiter, Chinese platform, academic,
  public-sector or federal
- career stage: student, early, experienced, senior or academic
- visual family: classic (portals), modern or sidebar (direct sharing)
- page intent: one page, two pages or automatic

The conversation language is not the output language. A user may write in
Chinese and request an English CV, or write in English and request both
editions. Never infer the output language solely from the language of the chat.

## Material-state detection

Use the first available material to choose a route:

| Material state | Route | Default behaviour |
|---|---|---|
| No CV, no structured background | from_scratch | Ask for routing, then conduct progressive background discovery |
| A few facts, a bio or one role only | hybrid | Preserve supplied facts and ask only for missing chronology/evidence |
| A complete CV with sections and dates | polish_rebuild | Audit facts, structure, market fit and visual hierarchy; ask targeted questions only |
| A CV plus a job description | job_tailoring | Parse the JD, build the evidence ledger, then tailor content and layout |
| CV with explicit “do not change wording” request | polish_rebuild + locked | Preserve wording; change only structure, typography and layout unless approval is given |

If the user supplies a CV in the same message as the request, inspect it before
asking broad questions. Do not ask for work history that is already present.

## First-turn routing

When the user has not supplied enough information, ask one compact routing
message. The first turn should contain no more than four questions:

1. What output do you want: Chinese, English, or both?
2. Which market or vacancy are you targeting: mainland China, UK, US,
   Europe/international, or not decided?
3. Are we starting from scratch, improving an existing CV, or tailoring it to a
   job description?
4. What role or job family are you targeting?

If the user has supplied a complete CV, ask only the unresolved routing items:
usually target market, output language, target role and whether content is locked
or may be rewritten.

Example Chinese first reply:

    我可以按三种方式做：
    A 从零搭建；B 基于现有 CV 重构；C 基于 CV + JD 定制。
    先确认 4 项：
    1) 产出：中文 / 英文 / 中英两份？
    2) 目标市场：中国大陆 / 英国 / 美国 / 欧洲或国际？
    3) 当前材料：从零 / 已有 CV / 已有 CV + JD？
    4) 目标岗位或岗位方向？

Example English first reply:

    I can work in three modes: A build from scratch, B rebuild an existing CV,
    or C tailor an existing CV to a job description.
    Please confirm: (1) Chinese, English, or both outputs; (2) target market;
    (3) your available material; and (4) target role or job family.

If the user has already answered some items, omit those questions. If the user
says “just make a CV” without clarifying output language, ask the output-language
question explicitly before committing to a final edition.

## From-scratch mode

Use progressive discovery. Do not send a 20-question form in the first turn.

### Round 1: target and identity

- target role or job family
- target market and likely application channel
- desired output language(s)
- approved display name and contact details
- current city/region and optional work-authorization context

### Round 2: chronology

Collect one role at a time:

- employer, role, location, start and end dates
- business line or project context
- scope: product, market, users, team, budget or stakeholders where relevant
- main responsibilities

### Round 3: evidence and outcomes

For each important role, ask targeted prompts:

- What changed because of your work?
- What did you deliver, launch, decide or improve?
- What was the scale: users, markets, teams, revenue, time, volume or scope?
- What numbers or documents can support the claim?
- Was the result yours, shared with a team, or owned by another function?

If the user has no number, keep a verifiable qualitative result. Do not invent a
metric or force a percentage.

### Round 4: education, credentials and languages

Ask only what the selected market and role need. Expand education for students
and early-career users; compress it for senior users. Collect credential issuer,
date, status and jurisdiction where relevant.

After each round, summarize the facts captured and show the next small question
set. The user should be able to correct the profile before prose is finalized.

## Existing-CV polish/rebuild mode

The first action is an audit, not a rewrite. Produce an internal or user-visible
checklist covering:

- facts preserved
- dates, titles, employers and metrics needing confirmation
- duplicated or weak content
- missing outcomes or scope
- market/channel mismatches
- language and translation issues
- typography, hierarchy, spacing and page-composition problems
- fields that should be omitted for the selected market

Then ask only high-impact questions that block a correct result:

- target market/channel and output language(s)
- target role or JD if missing
- whether wording is locked, polished or allowed to be rebuilt
- disputed dates, metrics, titles or ownership
- one or two missing outcomes if they materially change the CV

Do not ask the user to restate an experience already present in the CV. Treat the
existing CV as user-provided source material, not as permission to strengthen a
claim beyond what the user confirms.

The default transformation is “preserve facts, improve selection, wording,
hierarchy and layout”. Return a concise change report: retained, rewritten,
omitted, newly requested and still unverified.

## Hybrid mode

Use the supplied material as the baseline and ask only for missing fields that
prevent a usable edition, such as an absent date, role title, contact detail,
target role or evidence for a highlighted metric. Do not restart the full
from-scratch interview.

## Output-language strategy

- Chinese only: render zh-Hans or zh-Hant according to the selected locale and
  market policy.
- English only: render en-GB or en-US according to the target market and vacancy.
- Both: render two separate editions from the same fact IDs by default.
- Combined bilingual: only when explicitly requested; use complete language
  blocks or pages, not a dense line-by-line translation table.

Before rendering both editions, compare shared dates, numbers, metrics, ownership,
employers, titles and selected fact IDs. Missing required translation is a
blocking issue, not an invitation to invent a translation.

## Assumptions and user control

If the user explicitly asks for speed, the skill may produce a draft using
clearly labelled assumptions. It must list the assumptions and unresolved items,
and must not turn them into confirmed facts. If the user does not answer a
material routing question, ask again or produce a provisional draft with the
uncertainty visible; do not silently choose a culturally sensitive field policy.

## Request record

Persist or display the resolved request using
schema/cv-build-request.schema.json. Validate it with:

    python3 scripts/validate_request.py build-request.json

This makes the intake decision reproducible and keeps the conversation state
separate from the canonical CV profile.
