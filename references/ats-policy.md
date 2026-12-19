# ATS and artifact policy

ATS compatibility is tested as document readability and extraction quality, not
as a promise of interview success. Vendor behaviour varies, so every report must
name the checks and tools actually run.

## Application variant defaults

Use a single-column, text-first layout for online applications. Keep contact
details in the document body. Do not rely on a photo, icon, table, text box,
header, footer, or visual-only label to carry information.

Visual two-column layouts are allowed as a separate networking/direct-recruiter
variant and must be labelled accordingly.

## Required artifact checks

- A real selectable text layer exists.
- Name, email, phone, dates, section headings and key skills are recoverable.
- Reading order is sensible when extracted as plain text.
- Chinese glyphs, English glyphs, numbers and punctuation render without tofu or
  accidental splitting.
- Page count, file size, empty pages, clipping and overflow are reviewed.
- At least two extractors are used when both are installed; missing tools are
  reported rather than silently treated as passing.

The local scripts do not claim to emulate every commercial ATS.
