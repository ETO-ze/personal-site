# DuskRain Personal Site

This repository contains the public source and deployable static files for the
DuskRain personal main site and system entry page.

## Local preview

On Windows, install Python 3.10 or newer from python.org, then double-click
`Start DuskRain.cmd`. The first run creates an isolated Python environment,
installs the one pinned dependency, prepares a local SQLite database, and asks
whether to create a local owner account. It then opens
`http://127.0.0.1:8787/` in the default browser.

The USB migration package also carries a `wheelhouse/` dependency cache, so its
first start can install the account dependency without downloading it again.

The launcher serves the complete `site/` tree and forwards `/api/auth/*` to the
loopback-only account service on the same browser origin. Login, the investment
dashboard, its hidden owner tools, and site messages therefore work without a
production server. Local runtime files are kept in `.local-data/`; the Python
environment is kept in `.venv/`. Both directories are ignored by Git.

Double-click `Stop DuskRain.cmd` to stop both local processes. Starting again
reuses the local database. For a static-pages-only preview, run
`scripts\serve-static.ps1` directly.

Local email delivery is deliberately disabled, email verification is bypassed
only for this loopback development runtime, and OAuth/Longbridge credentials
are not configured. A fresh random signing secret is generated in memory each
time the launcher starts, so existing browser sessions are logged out after a
restart. Production secrets, SMTP app passwords, SSH keys, and the production
database are never included in the repository or portable source backup.

## Layout

- `site/`: deployable static website root.
- `site/index.html`: personal-site markup and the canonical root page.
- `site/personal/index.html`: DuskRain Control Nexus system entry page.
- `site/personal/personal.css`: personal-site styles.
- `site/personal/personal.js`: personal-site progressive interactions.
- `site/account/investment/`: public, read-only USD holdings dashboard for two accounts.
- `auth-service/`: account API plus the owner-only investment ledger and FIFO calculations.
- `site/assets/`: landing page assets.
- `site/personal/assets/`: personal site media.
- `tools/`: source asset and optimization utilities.
- `assets/`: retained source assets used by the utilities.
- `landing-index.html` and `personal-index.html`: compatibility copies retained
  for the original deployment workflow. `personal-index.html` is a generated,
  self-contained artifact; do not edit it directly.

## Editing the personal site

Edit the page structure in `site/index.html`, its styles in
`site/personal/personal.css`, and interactions in `site/personal/personal.js`.
Scroll reveals and pointer enhancement live in `personal.js` and respect
`prefers-reduced-motion` without requiring a framework or animation library.
Run `scripts\\sync-personal-page.ps1` before the original deployment workflow to
generate the self-contained `personal-index.html` from all three source files.
This preserves the prior one-file upload workflow. `Start DuskRain.cmd` does
this automatically; `scripts\\test-static-server.ps1` verifies it has not
drifted.

`tools/legacy-cosmic-scene.js` preserves an earlier unexecuted Three.js scene for
reference only. It is deliberately not served by the personal page.

## Production paths

- Personal main site: `/www/wwwroot/duskrain.cn/landing/index.html`
- System entry page: `/www/wwwroot/duskrain.cn/landing/personal/index.html`
- Main public URL: `https://duskrain.cn/`
- System entry URL: `https://duskrain.cn/personal/`
- Public investment URL: `https://duskrain.cn/account/investment/`

The investment manager intentionally uses an unlinked, owner-only route. Do not
add it to public navigation; possession of the route is not treated as
authorization because every management API also requires the owner session.

For a modular deployment, upload the entire `site/` tree so that
`personal/personal.css` and `personal/personal.js` accompany the personal page.
For the previous one-file personal-page workflow, first run
`scripts\\sync-personal-page.ps1`, then upload the generated
`personal-index.html` as `landing/index.html` and `landing-index.html` as
`landing/personal/index.html`. The generated one-file
artifact preserves the same lightweight reveal behavior without external
runtime dependencies.

Secrets, server credentials, Codex conversations, and private migration data
are intentionally excluded from this public repository.
