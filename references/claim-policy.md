# Claim and evidence policy

The CV builder is allowed to improve wording and ordering, but it must not
invent a fact, metric, employer, title, certification, award, scope, or level
of responsibility.

## Claim states

- \`confirmed\`: supported by at least one verified evidence item; eligible for a
  normal CV by default.
- \`provisional\`: plausible and sourced, but awaiting confirmation; include only
  when the user explicitly requests a draft and mark it in the report.
- \`historical\`: true for a dated past state; do not present it as current.
- \`needs_review\`: unresolved conflict or wording decision; excluded by default.
- \`unknown\`: not established; never render as a factual achievement.

Every achievement must point to \`evidence_ids\`. Every metric must point to its
own evidence. An inference may be used to suggest a question, never as proof.

## Safe rewriting

The builder may convert “负责/参与/推动” to a stronger English verb only when
the evidence supports the same scope. It must preserve team-vs-person ownership:
“the project team received an award” must not become “I won an award”.

## Job tailoring

Job requirements are evidence queries, not facts. If a requirement is missing,
report a gap. If it appears only in an unverified claim, report \`unverified\`.
Never insert a JD keyword into a CV bullet without an existing supporting fact.
