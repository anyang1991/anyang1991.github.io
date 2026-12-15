# Yang An (安洋) — Personal Website

This repository contains Yang An's independent personal website, available at [anyang.space](https://anyang.space).

The site is built as static HTML, CSS and JavaScript and does not require a Jekyll build step.

## Local preview

Run one of the following commands from the repository root, then open the address shown in the terminal:

```bash
npx --yes serve .
# or
python -m http.server 8080
```

## Research index

The public index at `/agent/` is discoverable via `/llms.txt`, page metadata and
the sitemap. It stays out of the main navigation. Only include public information.

After editing the profile, CV, publications, projects or Lab, regenerate the
index and metadata with Python 3.10+ from the repository root.

```bash
python -m pip install beautifulsoup4 Jinja2
python scripts/build_agent.py
python scripts/build_agent.py --check
```

Site HTML provides the bibliographic and profile data. Add reviewed notes to
`scripts/evidence.json` under the paper's URL slug. Count pages from the first
PDF page and distinguish simulation from measurements. Check the author and
language maps in `scripts/build_agent.py` for abbreviated bylines or new tools.
The files under `data/`, `agent/`, the discovery files and marked HTML
metadata blocks are generated outputs.

The daily updater runs `python scripts/sync_metrics.py` using only the standard
library. It reads `assets/data/scholar.json` and refreshes the static counters
and dates in both HTML pages. When deploying this change, update the separate
launchd copy of `scholar_daily.py` after the Mac checkout has the new script.
The GitHub workflow is a manual fallback.

## Rights and notices

- Yang An's original code, design, illustrations and content are covered by [COPYRIGHT.md](COPYRIGHT.md).
- Third-party rights, including the upstream MIT permission and copyright text, remain in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
