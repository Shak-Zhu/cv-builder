// CV visual families: classic, modern and sidebar.
// scripts/render_family.py writes cv-data.json. This file only lays out what
// it is given. Fonts, palette, sizes and margins come from
// presets/visual-families.json through the "style" object.

#let data = json("cv-data.json")
#let st = data.style
#let sz = st.size
#let fam = st.family
#let cjk = data.is_cjk
#let lab = data.labels
#let ink = rgb(st.colors.ink)
#let muted = rgb(st.colors.muted)
#let accent = rgb(st.colors.accent)
#let rulec = rgb(st.colors.rule)
#let panel = rgb(st.colors.panel)

#set document(title: data.name + " CV", author: data.name)

// Sidebar panel: a tinted rectangle drawn in the page background. It starts
// where the two-column grid starts (marked with <sidebar-start>) and runs to
// the bottom margin, so the left column reads as one finished panel even
// when the right column is longer or shorter.
#let side-panel = context {
  let starts = query(<sidebar-start>)
  if starts.len() > 0 {
    let p = starts.first().location().position()
    let cur = here().page()
    if cur >= p.page {
      let panel-top = if cur == p.page { p.y } else { st.margin.top * 1mm }
      let panel-bottom = data.geometry.page_h * 1mm - st.margin.bottom * 1mm
      place(top + left, dx: st.margin.x * 1mm, dy: panel-top,
        rect(width: data.geometry.panel_w * 1mm, height: panel-bottom - panel-top, fill: rgb(st.colors.panel), stroke: none))
    }
  }
}

#set page(
  paper: if data.paper == "a4" { "a4" } else { "us-letter" },
  margin: (x: st.margin.x * 1mm, top: st.margin.top * 1mm, bottom: st.margin.bottom * 1mm),
  background: if fam == "sidebar" { side-panel } else { none },
  footer: context {
    let total = counter(page).final().first()
    if total > 1 {
      set text(size: sz.meta * 1pt, fill: muted)
      align(right)[#data.name #h(0.8em) #counter(page).display() / #total]
    }
  },
)
#set text(font: st.fonts.body, size: sz.body * 1pt, fill: ink, lang: data.lang, region: data.region, hyphenate: false)
#set par(leading: sz.leading * 1em, spacing: sz.leading * 1em, justify: false)
#set list(marker: text(fill: muted)[•], indent: 0pt, body-indent: 0.55em, spacing: sz.bullet_gap * 1pt)

#let meta(body) = text(size: sz.meta * 1pt, fill: muted, body)
#let dot-sep = [#h(0.45em)#text(fill: rulec)[·]#h(0.45em)]
// Keep contact lines from wrapping with a dangling separator: up to three
// items share the first line, the rest go on a second line.
#let contact-inline = {
  let cs = data.contacts
  if cs.len() <= 3 {
    meta(cs.map(c => box(c)).join(dot-sep))
  } else {
    meta(stack(dir: ttb, spacing: 4pt,
      cs.slice(0, 3).map(c => box(c)).join(dot-sep),
      cs.slice(3).map(c => box(c)).join(dot-sep)))
  }
}

#let section-title(title, first: false) = {
  let above = if first { 0pt } else { sz.section_gap * 1pt }
  let shown = if cjk { title } else { upper(title) }
  if st.section_style == "rule-below" {
    block(above: above, below: 7pt, sticky: true, width: 100%, stack(dir: ttb, spacing: 3.5pt,
      text(font: st.fonts.head, size: sz.section * 1pt, weight: "bold", fill: accent, tracking: if cjk { 0em } else { 0.1em }, shown),
      line(length: 100%, stroke: 0.5pt + rulec)))
  } else if st.section_style == "rule-right" {
    let label = if cjk {
      text(fill: accent, title)
    } else {
      let cl = title.clusters()
      let n = calc.min(3, cl.len())
      text(fill: accent, cl.slice(0, n).join()) + text(fill: ink, cl.slice(n).join())
    }
    block(above: above, below: 7pt, sticky: true, width: 100%,
      grid(columns: (auto, 1fr), column-gutter: 9pt, align: horizon,
        text(font: st.fonts.head, size: sz.section * 1pt, weight: "bold", label),
        line(length: 100%, stroke: 0.6pt + rulec)))
  } else {
    // Sidebar labels: capitals with light tracking. Heavier tracking made
    // PDF text extraction split words ("E DU CATI O N").
    block(above: above, below: 6pt, sticky: true, width: 100%,
      text(font: st.fonts.head, size: sz.section * 1pt, weight: "bold", fill: accent, tracking: if cjk { 0em } else { 0.04em }, shown))
  }
}

#let bullets(items) = if items.len() > 0 {
  block(above: 4pt, below: 0pt, list(..items.map(b => [#b])))
}

// Jobs lead with the role in classic and sidebar. Modern leads with the
// organisation, as Awesome-CV does.
#let lead-pair(e) = if e.kind == "job" and fam != "modern" { (e.role, e.name) } else { (e.name, e.role) }

#let entry-classic(e) = {
  let (a, b) = lead-pair(e)
  block(above: 0pt, below: sz.entry_gap * 1pt, breakable: false, width: 100%, {
    grid(columns: (1fr, auto), column-gutter: 12pt,
      text(weight: "bold", a),
      meta(box(e.date)))
    let sub = (b, e.place).filter(x => x != "")
    if sub.len() > 0 {
      block(above: 3pt, below: 0pt,
        if cjk { meta(sub.join(" · ")) } else { text(size: sz.meta * 1pt, fill: muted, style: "italic", sub.join(", ")) })
    }
    if e.summary != "" { block(above: 4pt, below: 0pt, text(fill: muted, e.summary)) }
    bullets(e.bullets)
  })
}

#let entry-modern(e) = block(above: 0pt, below: sz.entry_gap * 1pt, breakable: false, width: 100%, {
  grid(columns: (1fr, auto), column-gutter: 12pt, row-gutter: 4pt,
    text(weight: "bold", e.name),
    text(size: sz.meta * 1pt, fill: accent, style: if cjk { "normal" } else { "italic" }, e.place),
    text(size: sz.meta * 1pt, fill: muted, weight: "bold", tracking: if cjk or e.kind == "edu" { 0em } else { 0.04em }, if cjk or e.kind == "edu" { e.role } else { upper(e.role) }),
    meta(box(e.date)))
  if e.summary != "" { block(above: 5pt, below: 0pt, text(fill: muted, e.summary)) }
  bullets(e.bullets)
})

#let entry-side(e) = {
  let (a, b) = lead-pair(e)
  block(above: 0pt, below: sz.entry_gap * 1pt, breakable: false, width: 100%, {
    text(weight: "bold", a)
    let sub = ()
    if b != "" { sub.push(text(fill: accent, b)) }
    if e.date != "" { sub.push(box(e.date)) }
    if e.place != "" { sub.push(e.place) }
    if sub.len() > 0 { block(above: 3pt, below: 0pt, meta(sub.join(dot-sep))) }
    if e.summary != "" { block(above: 4pt, below: 0pt, text(fill: muted, e.summary)) }
    bullets(e.bullets)
  })
}

// Every item in the sidebar panel uses this one pattern: a bold first line,
// an optional regular second line, and an optional muted third line.
#let side-item(primary, secondary: "", note: "") = block(above: 0pt, below: 9pt, breakable: false, width: 100%, {
  text(weight: "bold", primary)
  if secondary != "" { block(above: 3pt, below: 0pt, secondary) }
  if note != "" { block(above: 3pt, below: 0pt, meta(note)) }
})

#let rows-grid(rows) = grid(columns: (auto, 1fr), column-gutter: 14pt, row-gutter: 6pt,
  ..rows.map(r => (text(weight: "bold", r.label), [#r.value])).flatten())

#let impact-row(items) = if items.len() >= 2 {
  let n = calc.min(items.len(), 3)
  block(above: 11pt, below: 0pt, width: 100%,
    grid(columns: (1fr,) * n, column-gutter: 14pt,
      ..items.slice(0, n).map(m => block(inset: (left: 9pt, y: 1pt), stroke: (left: 1.6pt + accent), {
        text(font: st.fonts.head, size: sz.impact * 1pt, weight: "bold", fill: ink, m.value)
        linebreak()
        meta(m.label)
      }))))
}

#let header-classic = {
  block(below: 0pt, text(font: st.fonts.name, size: sz.name * 1pt, weight: if cjk { "bold" } else { "regular" }, data.name))
  block(above: 7pt, below: 0pt, text(size: sz.headline * 1pt, fill: accent, data.headline))
  block(above: 6pt, below: 0pt, contact-inline)
}

#let header-modern = align(center, {
  block(below: 0pt, {
    if cjk or data.name_last == "" {
      text(font: st.fonts.name, size: sz.name * 1pt, weight: "bold", data.name)
    } else {
      text(font: st.fonts.name, size: sz.name * 1pt, weight: "regular", data.name_first + " ")
      text(font: st.fonts.name, size: sz.name * 1pt, weight: "bold", data.name_last)
    }
  })
  block(above: 8pt, below: 0pt, text(size: sz.headline * 1pt, fill: accent, weight: "bold", tracking: if cjk { 0em } else { 0.06em }, if cjk { data.headline } else { upper(data.headline) }))
  block(above: 7pt, below: 0pt, contact-inline)
})

#let header-sidebar = {
  grid(columns: (1fr, auto), column-gutter: 18pt, align: (left + bottom, right + bottom),
    {
      block(below: 0pt, text(font: st.fonts.name, size: sz.name * 1pt, weight: if cjk { "bold" } else { "regular" }, data.name))
      block(above: 8pt, below: 0pt, text(font: st.fonts.head, size: sz.headline * 1pt, weight: "bold", fill: accent, tracking: if cjk { 0em } else { 0.04em }, if cjk { data.headline } else { upper(data.headline) }))
    },
    meta(stack(dir: ttb, spacing: 3.5pt, ..data.contacts.map(c => align(right, c)))))
}

#let summary-block(width: 100%) = block(above: 0pt, below: 0pt, width: width, text(data.summary))

#if fam == "modern" {
  header-modern
  section-title(lab.summary)
  summary-block()
  impact-row(data.impacts)
  section-title(lab.experience)
  for e in data.jobs { entry-modern(e) }
  if data.projects.len() > 0 {
    section-title(lab.projects)
    for e in data.projects { entry-modern(e) }
  }
  section-title(lab.education)
  for e in data.education { entry-modern(e) }
  if data.extra_rows.len() > 0 {
    section-title(lab.skills_block)
    rows-grid(data.extra_rows)
  }
} else if fam == "sidebar" {
  header-sidebar
  v(14pt)
  [#metadata("sidebar") <sidebar-start>]
  block(above: 0pt, below: 0pt, grid(columns: (data.geometry.panel_w * 1mm, 1fr), column-gutter: 0pt,
    inset: (x, y) => if x == 0 { (x: 11pt, y: 13pt) } else { (left: 18pt, top: 13pt, bottom: 4pt) },
    {
      section-title(lab.education, first: true)
      for e in data.education { side-item(e.name, secondary: e.role, note: e.date) }
      if data.skill_groups.len() > 0 {
        section-title(lab.skills)
        let comma = if cjk { "、" } else { ", " }
        for g in data.skill_groups { side-item(g.label, secondary: g.items.join(comma)) }
      }
      if data.certs.len() > 0 {
        section-title(lab.certifications)
        for c in data.certs { side-item(c.name, note: c.detail) }
      }
      if data.langs.len() > 0 {
        section-title(lab.languages)
        for l in data.langs { side-item(l.name, note: l.detail) }
      }
    },
    {
      section-title(lab.summary, first: true)
      summary-block()
      section-title(lab.experience)
      for e in data.jobs { entry-side(e) }
      if data.projects.len() > 0 {
        section-title(lab.projects)
        for e in data.projects { entry-side(e) }
      }
    },
  ))
} else {
  header-classic
  if cjk {
    section-title(lab.summary)
    summary-block()
  } else {
    block(above: 15pt, below: 0pt, summary-block(width: 92%))
  }
  section-title(lab.experience)
  for e in data.jobs { entry-classic(e) }
  if data.projects.len() > 0 {
    section-title(lab.projects)
    for e in data.projects { entry-classic(e) }
  }
  section-title(lab.education)
  for e in data.education { entry-classic(e) }
  if data.extra_rows.len() > 0 {
    section-title(lab.skills_block)
    rows-grid(data.extra_rows)
  }
}

