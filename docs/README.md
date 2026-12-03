# Guides

The help site (`public/docs/`, and each customer's own copy) is built from these files and from the app itself.
Nothing in `public/docs/` is edited by hand.

| Path | What it is |
| --- | --- |
| `guides/*.md` | One guide per job, in plain Markdown with a short header (below). |
| `scenes.js` | How to set up each screenshot in the practice app. |
| `fixtures/` | Sample files the scenes use, like a tank list to import. |

## Rebuild

```bash
python3 build_index.py src/bin-to-bottle.html
node ops/docs/make_docs.js --site public --out public/docs
```

The build opens the practice app at phone size with the clock fixed on 28 October 2026, takes every screenshot,
and stops with a list of problems if a guide no longer matches the app:

- a guide names a button (`act:`) or screen (`page:`) the app no longer has,
- a guide uses a screenshot (`shot:`) that has no scene,
- a scene can't find what it points at.

Fix the guide or the scene and run it again. A customer's copy is built the same way by `ops/build_site.py`,
with their company name, addresses and support email filled in.

## Writing a guide

```markdown
---
id: press-run                 file name of the page, and the link from the app's Help page
title: Run the press
role: crew                    start, owner, crew, packaging, office or maintenance
order: 20                     position within the role
minutes: 8
summary: One sentence on what you'll be able to do.
practice: runs                screen the "Try it" link opens: page, page/id or page//tab
checks: page:runs act:newRun  every screen and button the guide relies on
---
```

- Write steps in the order someone does the job, one action per step, using the exact words on the button
  in **bold**.
- `![What the picture shows](shot:scene-id)` adds a screenshot; add the scene to `scenes.js`.
- `> **Tip:**` and `> **Important:**` make call-out boxes.
- `{{company}}`, `{{app_url}}`, `{{practice_url}}` and `{{support}}` are filled in per customer.
