# DuskRain Personal Site

This repository contains the public source and deployable static files for the
DuskRain landing page and personal site.

## Local preview

On Windows, double-click `Start DuskRain.cmd`. The launcher starts a local
static server and opens `http://127.0.0.1:8787/` in the default browser.

The preview requires only Windows PowerShell. No Node.js or Python installation
is required.

## Layout

- `site/`: deployable static website root.
- `site/index.html`: DuskRain landing page.
- `site/personal/index.html`: personal site.
- `site/assets/`: landing page assets.
- `site/personal/assets/`: personal site media.
- `tools/`: source asset and optimization utilities.
- `assets/`: retained source assets used by the utilities.
- `landing-index.html` and `personal-index.html`: working copies retained for
  compatibility with the original deployment workflow.

## Production paths

- Landing page: `/www/wwwroot/duskrain.cn/landing/index.html`
- Personal site: `/www/wwwroot/duskrain.cn/landing/personal/index.html`
- Public URL: `https://duskrain.cn/personal/`

Secrets, server credentials, Codex conversations, and private migration data
are intentionally excluded from this public repository.

