# SoleTechie

Source for soletechie.com, a projects site by Lokesh Adusumalli. Hosted on GitHub Pages.

## Files

- `index.html`: the whole site (projects, certifications, about)
- `css/main.css`: styles
- `js/main.js`: scroll reveal and small interactions
- `CNAME`: the custom domain

- `us-job-map/`: the US job map, a self-contained static app at soletechie.com/us-job-map. To move it later, copy the folder to its own repository and leave a redirect here.
- `job-map-data/`: scripts that rebuild the job map's data
- `.github/workflows/update-job-map.yml`: the weekly update

## Job map updates

Every Tuesday, GitHub looks for new files from O*NET, the Census Bureau, BLS and the Labor Department. If any changed, it rebuilds the data, compares it with the live version, and opens a pull request with a short report. Merge it to publish. If a check fails, it opens an issue and the site keeps the last good data.

- To run it now: Actions, Update job map data, Run workflow.
- To let it open pull requests itself: Settings, Actions, General, then tick "Allow GitHub Actions to create and approve pull requests". Without this, it opens an issue with a link instead.
- To rebuild on your own computer: in `job-map-data`, run `pip install -r requirements.txt`, then `python sources.py download`, `build_jobs.py`, `build_places.py`, `build_filings.py` and `check.py`. The downloads take about 4 GB.
- GitHub pauses weekly jobs in public repositories after 60 days without activity. It emails you first.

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
