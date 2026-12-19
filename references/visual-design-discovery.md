# Visual design discovery for CVs

Version: 0.3.0 (2026-12-19)

This reference records the research used by the visual CV subsystem. It is a
decision aid, not a promise that every source applies to every employer. A
vacancy, application channel, accessibility need, locale and candidate request
override a market default.

## What the research changes

The target is a small set of well-made layouts that all read from one
evidence-backed profile, with enough controlled variation that two people
using the skill do not receive the same page. The pipeline is:

canonical facts -> visual family and palette -> spacing chosen to fit the
page count -> Typst PDF -> PDF checks, layout audit and a human look

A successful PDF is an artifact check. It is not an aesthetic verdict.

## Evidence levels

| Level | Meaning | Examples |
|---|---|---|
| normative/technical | A specification or tool contract that can guide implementation | W3C CLReq; Unicode line breaking; Typst text/layout reference |
| practice guidance | A reputable career or design guide describing common practice | Oxford Careers; Harvard FAS; Vignelli Canon |
| ecosystem observation | A public product or project pattern, useful but not a universal rule | RenderCV, Reactive Resume, JSON Resume, FlowCV |
| local design rule | A cv-builder policy derived from the above and tested in this repository | one accent role; omission ledger; page occupancy diagnostics |

Do not turn a practice guide into a legal requirement, and do not turn a
product feature into evidence that the feature is good design.

## Design and information architecture

The Vignelli Canon treats graphic design as organisation of information and the
grid as a way to create order, alignment and deliberate variation. The useful
CV consequences are:

- define page margins, text measure, rails, gutters and alignment anchors;
- make date placement a stable information channel, not a decoration;
- use white space as a hierarchy and sequence device, not leftover empty area;
- limit type roles and accent roles so the page has one clear first focus;
- make a two-page CV a sequence: page one establishes identity and evidence,
  page two carries a meaningful supporting theme;
- allow variation through composition and content emphasis, not random colours.

Source: [The Vignelli Canon, RIT Vignelli Center](https://www.rit.edu/vignellicenter/sites/rit.edu.vignellicenter/files/documents/The%20Vignelli%20Canon.pdf).

These are design principles rather than measurable laws. The local visual
audit therefore reports geometric proxies and explicitly does not score taste.

## Typography and CJK-Latin composition

W3C CLReq describes Chinese punctuation, line composition and Western text in
Chinese layout. Unicode line-breaking rules and Typst text settings provide
the implementation boundary. The local rules are:

- choose locale and script coverage before choosing a display voice;
- keep CJK region explicit: Simplified Chinese is not a substitute for
  Traditional Chinese Taiwan/Hong Kong shaping;
- test CJK, Latin, numbers, percentages, dates, URLs, email, B2B, API, SQL,
  CI/CD, full-width brackets and dashes in the actual PDF;
- do not add ASCII spaces mechanically at every Han-Latin boundary;
- keep URLs, email addresses, percentages and date tokens intact where the
  renderer allows it;
- prevent opening punctuation at a line end and closing punctuation at a line
  start when the selected engine supports the rule;
- calibrate CJK and Latin optical size/weight separately. Equal point sizes do
  not imply equal perceived size or baseline weight;
- use no more than two font families in a visual family and no more than five
  semantic size roles: name, headline, section, body and metadata.

Source: [W3C Requirements for Chinese Text Layout](https://www.w3.org/TR/clreq/).
Typst implementation references: [text](https://typst.app/docs/reference/text/text/),
[grid](https://typst.app/docs/reference/layout/grid/) and
[styling](https://typst.app/docs/reference/styling/). Exact API behaviour is
checked against the installed version before changing templates.

## Market and channel differences

The following are defaults, not universal rules:

| Context | Default information direction | Default visual guardrail |
|---|---|---|
| Mainland China attachment | A4; education, credentials, projects and local terminology may carry more weight; photo or birth month/year only when the channel or user explicitly authorises it | information-first CJK layout; do not add sensitive fields just to fill space |
| UK professional CV | A4; concise profile, reverse chronology, evidence and role relevance | usually no photo or birth date; one or two pages according to evidence and vacancy |
| US commercial resume | Letter; early-career applications commonly prioritise one page and measurable achievement | usually no photo, age, birth date, gender, family or nationality; ATS-safe reading order |
| academic, federal or public-sector channel | follow the specific form and notice | do not infer commercial resume rules; inspect official channel requirements |

Oxford and Harvard career guidance are practice sources for these tendencies,
not guarantees for every employer. The project also keeps a separate ATS
boundary because parsing differs by platform. See [ATS policy](ats-policy.md).

Sources: [Oxford Careers](https://www.careers.ox.ac.uk/), [Harvard FAS Career Services](https://careerservices.fas.harvard.edu/resources/create-a-strong-resume/), and [Greenhouse resume parsing guidance](https://support.greenhouse.io/hc/en-us/articles/200989175-Unsuccessful-resume-parse).

## Ecosystem lessons

| Project | Reusable lesson | Boundary |
|---|---|---|
| RenderCV | separate data, schema, design configuration and Typst/Jinja templates; use custom themes when the composition really differs | a theme parameter does not decide information hierarchy or market fit |
| Typst | express grids, columns, page sequence, local style overrides and script-aware text | freedom without a grammar creates one-off, untestable layouts |
| Reactive Resume | keep content and design controls separate; use semantic section/entry selectors; support fit checks | many controls do not equal good art direction |
| FlowCV | a template family can reuse content while varying topology and density | a large template count may hide a few repeated topologies |
| JSON Resume | stable content schema plus a theme registry is a useful interchange boundary | it cannot replace evidence, claim status or market-specific policies |

Sources: [RenderCV](https://github.com/rendercv/rendercv), [RenderCV design field](https://docs.rendercv.com/user_guide/yaml_input_structure/design), [Reactive Resume](https://github.com/AmruthPillai/Reactive-Resume), [FlowCV](https://flowcv.com), and [JSON Resume](https://jsonresume.org/).

## Reference CVs measured (2026-12-19)

Public CVs with strong community reception were downloaded and measured with
the same page-ink script used on our output. Ink is the share of sampled
pixels that are dark; bottom is empty space below the last line.

| Reference | Stars | Ink | Bottom empty | What to learn |
|---|---|---|---|---|
| posquit0/Awesome-CV | 29k | 0.05 | 5% | light first name, bold surname, one accent colour, section rule to the margin |
| deedy/Deedy-Resume | 5k | 0.09 | 4% | narrow left column for education and skills, letterspaced section labels |
| sb2nov/resume | 7k | 0.10 | 5% | dense single column, date flush right |
| jakegut/resume | 2.8k | 0.07 | 12% | small caps headings with a hairline, italic organisation line |
| billryan/resume, hijiangtao/resume | 11.6k, 3.8k | 0.09 | 8% | Chinese single column, bold section titles, compact dates |
| stuxf/basic-typst-resume-template | 0.3k | 0.08 | 7% | Typst baseline for ATS-safe layout |

Our previous layouts measured ink 0.02 to 0.03 with 38% to 42% of the page
empty at the bottom. The new families measure ink 0.06 to 0.08 with 5% to 16%
empty, inside the reference range. Sources: the GitHub repositories above and
https://practicaltypography.com/resumes.html.

## Type pairing

An early version mixed unrelated faces (XCharter or Gentium for Latin with
Songti or PingFang for Chinese), and the English and Chinese editions looked
like different documents. Each family now uses one matched system. Source
Serif 4 pairs with Noto Serif SC/TC, and Source Sans 3 pairs with Noto Sans
SC/TC. Adobe designed the Source families alongside Source Han, which Google
distributes as Noto CJK, so stroke weight and proportions agree across
scripts. Simplified and Traditional editions load separate SC and TC fonts.

## Acceptance rules

A visual edition is ready when:

1. every fact on the page traces to the profile, and no fact was dropped to
   make the page fit;
2. the PDF passes page geometry, text extraction, font embedding and Unicode
   map checks, with no template code in the text;
3. Simplified and Traditional editions contain only their own script;
4. visual_audit.py reports pass or warning, and a person has looked at the
   rendered page;
5. an ATS-safe classic edition exists whenever the delivered edition is
   modern or sidebar.

The audit can flag a page that is too empty, too dense, top-heavy, poorly
balanced or structurally ambiguous. It cannot decide whether the candidate's
visual voice is tasteful; that remains a design review decision.

