---
title: "Talk title"
author: "Peter Nutter"
date: "Month Year"
fonts: {heading: "Fira Sans", body: "Fira Sans"}
custom_css: theme.css
footer: {right: "auto"}
---

<!-- layout: title-left -->
# Talk title

<div class="colloquium-title-rule"></div>
<div class="colloquium-title-meta">
<p class="colloquium-title-name">Peter Nutter</p>
<p>Venue, Month Year</p>
</div>

---

<!-- animate: bullets -->
## Bullets and a paper footer

<div class="paperfoot">
<div><em>Paper title</em><br><strong>Nutter</strong>*, Coauthor* · Venue Year</div>
<div class="logos"><!-- <img src="assets/logo.svg"> --></div>
</div>

- **Problem:** one short phrase
- **Idea:** one short phrase
- **Result:** one short phrase

<!-- notes: What to say on this slide. -->

---

<!-- columns: 1/1 -->
## Math next to a chart (placeholder data)

$$\theta_{\text{new}} = \theta_{\text{old}} - \eta \nabla_\theta \mathcal{L}(\theta)$$

|||

```chart
type: bar
height: 380
data:
  labels: [A, B, C]
  datasets:
    - label: Series name
      data: [20, 60, 25]
      color: "#eb811b"
```

---

<!-- columns: 55/45 -->
## Chat transcript

```conversation
size: 0.8
messages:
  - role: user
    content: "Prompt goes here."
  - role: assistant
    model: "model name"
    content: "Response with **bold** for the key part."
```

|||

```box
title: What to notice
tone: accent
content: |
  - First point
  - Second point
```
