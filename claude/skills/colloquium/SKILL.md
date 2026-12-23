---
name: colloquium
description: Build talk slides from markdown with Colloquium (HTML + PDF). Use when Peter asks for slides, a deck or a talk, mentions colloquium, or wants a Beamer/Quarto deck ported to it. Not for decks that must be delivered as PowerPoint or Google Slides, or for editing a deck that stays in Quarto.
---

# Colloquium

One markdown file becomes an HTML deck and a PDF. Slides are a fixed 1280x720 canvas.
Checked against version 0.3.1. Full reference, when this file is not enough:
`curl -s https://raw.githubusercontent.com/natolambert/colloquium/main/README.md`

## Say this before starting, if it applies

- Peter needs speaker notes on screen while presenting: there is no presenter view. Use Quarto, or a separate notes PDF.
- The venue wants an editable `.pptx`: that export drops chat blocks, boxes and custom CSS, and prints math as raw LaTeX.

## Workflow

1. Copy `starter/talk.md` and `starter/theme.css` (next to this file) into the talk's folder. Put figures in `assets/`.
2. Write the slides.
3. Render and look at every slide:
   ```bash
   uvx colloquium capture talk.md -o .preview    # .preview/slide-01.png, ... (needs Chrome and gs)
   ```
   Read each PNG. Check for cut-off text, small figures, wrapped footers and low contrast. Fix, then capture again.
4. Export: `uvx colloquium export talk.md` writes `talk.pdf`. `uvx colloquium build talk.md` writes `talk.html`.

For Peter's own editing: `uvx colloquium serve talk.md` (live reload, port 8090).

## Content

- The words on the slides are Peter's. Port or arrange that text. If a slide needs new text, propose it and mark it as yours.
- Never invent numbers, results or citations. Label placeholder data on the slide itself.
- One idea per slide, about three short bullets. The usual pattern is `**Problem:** retraining is slow`.
- Sentence case titles.

## Syntax

| Want | Write |
|---|---|
| New slide | `---` on its own line, blank line on both sides |
| Title slide / content slide | `# Title` / `## Title` |
| Columns | `<!-- columns: 40/60 -->`, then `\|\|\|` between columns |
| Rows | `<!-- rows: 35/65 -->`, then `===` between rows |
| Reveal bullets one by one | `<!-- animate: bullets -->` |
| Reveal what follows on click | `<!-- step -->` |
| Section divider | `<!-- layout: section-break -->` |
| Speaker notes | `<!-- notes: ... -->` |
| Math | `$x$`, `$$x$$` |
| Citation | `[@key]`, with `bibliography: refs.bib` in the frontmatter. The References slide is automatic |
| Backup slides after references | `<!-- after: references -->` |
| Chart, chat transcript, callout | fenced `chart`, `conversation`, `box` blocks with YAML inside (see the starter) |

Title layouts: `title-left`, `title-sidebar`, `title-banner`. Text size: `<!-- size: small -->`.

## Gotchas

- **Too much text is cut off with no warning.** Only the PNGs show it. Split the slide before you shrink the text.
- **Image width:** `![](x.png){width=60%}` prints `{width=60%}` on the slide. Use `<img src="x.png" style="width: 60%; display: block; margin: 0 auto;">`.
- **Small SVGs stay small,** even with `img-fill`. Set the width with `<img>` as above.
- **PDF figures do not display.** Convert them: `pdftocairo -svg fig.pdf fig.svg`. Compile TikZ to a standalone PDF first.
- **Raw LaTeX blocks do not work.** Rewrite layout as HTML and CSS. `.paperfoot` in the theme replaces a Beamer paper footer.
- **Anything after an animated list waits for the last bullet,** the paper footer included. Put `.paperfoot` directly under the heading, as in the starter.
- **`export --pptx` crashes on SVG images.** Use PNGs for that export: `uvx --from 'colloquium[pptx]' colloquium export talk.md --pptx`.

## Sharing

- The HTML is not self-contained: send `assets/` with it. Math, code colours, charts and fonts load from the internet, so take the PDF to the venue.
- **Speaker notes are readable in the HTML** (base64 in each slide). Before you share or publish the HTML, build it from a copy without notes:
  ```bash
  perl -0pe 's/<!--\s*notes\s*:.*?-->//gs' talk.md > talk-public.md && uvx colloquium build talk-public.md
  ```
  The PDF does not contain them.
