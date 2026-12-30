# Demo page

The dashboard with all results published on RoHub, in one HTML file. It opens
with a double-click: no installation, no internet, no RoHub login. It is a
snapshot, so new results need a new file.

Make it, from the repository's main folder (needs the login in `app/.env`):

```bash
.venv/bin/python demo/make_demo.py
open demo/dashboard-demo.html
```

- `make_demo.py` collects the data and writes the page.
- `build-ui.mjs` builds the UI for it.

The workflow `.github/workflows/dashboard-page.yml` makes the same page on
GitHub and puts it on the branch `gh-pages`, for GitHub Pages. GitHub only
reads workflows from that folder, so the file cannot be here.

The dashboard itself does not use this folder.
