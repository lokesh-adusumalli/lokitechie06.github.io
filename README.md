# SoleTechie

Source for soletechie.com, a projects site by Lokesh Adusumalli. Hosted on GitHub Pages.

## Files

- `index.html`: the whole site (projects, certifications, about)
- `css/main.css`: styles
- `js/main.js`: scroll reveal and small interactions
- `CNAME`: the custom domain

## Adding a project

Copy one `proj-card` block in the Projects section of `index.html`, then edit the name, description, tags and status. Commit and push; the site redeploys in about a minute.

Writing lives in The Stack Architect newsletter: https://thestackarchitect.substack.com

## Adding a note

Notes are Markdown files in `_posts/`, named `YYYY-MM-DD-short-title.md`. GitHub Pages builds them into `/notes/`.

```
---
title: "The title"
date: 2027-01-04
format: Field note      # or: One number, Build log
theme: "Optional theme line"
---

The note, in Markdown.
```

A note dated in the future does not appear until the site is rebuilt on or after that date, so commit each note on the day it should go live.
