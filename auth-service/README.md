# DuskRain community accounts

This is the email/password account service used by comments and public member
profiles. It is intentionally separate from Authelia: community members never
inherit access to private administration routes.

## Included flows

- Register with display name, email, and password.
- Verify email by a single-use, 24-hour link.
- Log in with a short session or a 30-day remembered session.
- Request and complete a one-hour password reset.
- Read the current session, update the public display name, change password,
  revoke other sessions, and log out.
- Disable accounts or create a pre-verified owner/member through `manage.py`.
- Sign in with Google or GitHub through Authorization Code + PKCE. Provider
  access tokens are used once for identity lookup and are never stored.

Passwords use Argon2id (`m=19456`, `t=2`, `p=1`). Passwords are 15–128 Unicode
characters, with no arbitrary composition rules. Session and action tokens are
random values; only keyed hashes are stored in SQLite. Unsafe requests require
an exact same-origin header and a double-submit CSRF token. The service also
uses per-IP and per-email rate limits and stores only keyed IP/user-agent
fingerprints in its audit/session tables.

## Local setup

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt
export DUSKRAIN_AUTH_SECRET="$(openssl rand -hex 32)"
export DUSKRAIN_AUTH_DB="$PWD/local-auth.sqlite3"
export DUSKRAIN_AUTH_MAIL_MODE=log
.venv/bin/python -m unittest -v test_server.py
```

`DUSKRAIN_AUTH_MAIL_MODE=log` is development-only and writes action links to
stderr. Production must use `smtp`; `disabled` deliberately blocks registration
and password reset while email verification is required.

## Production layout

- Application and venv: `/opt/duskrain-auth/`
- Secrets: `/etc/duskrain-auth.env` (`root:root`, mode `0600`)
- Database: `/var/lib/duskrain-auth/auth.sqlite3`
- Unit: `/etc/systemd/system/duskrain-auth.service`
- Nginx include: `/www/server/nginx/conf/duskrain-auth.location.conf`
- Public pages: `/www/wwwroot/duskrain.cn/landing/login/`, `/account/`, `/auth/`

Gmail SMTP uses `smtp.gmail.com:465` with SSL, the complete Google email
address, and an app password. OAuth buttons are advertised by `/config` only
after the matching client id and secret are both configured.

OAuth callback URLs:

- `https://duskrain.cn/api/auth/oauth/google/callback`
- `https://duskrain.cn/api/auth/oauth/github/callback`

Guestbook API:

- `GET /api/auth/guestbook` is public and returns the latest entries.
- `POST /api/auth/guestbook` requires a valid session, same-origin CSRF token,
  and a plain-text body of at most 500 characters.

## HSBC trade-history import

`import_hsbc_trades.py` accepts the HSBC workbook format used by this site. It
reads only the `交易明细` sheet and requires columns A-J to be `日期`, `股票代码`,
`股票名称`, `方向`, `数量`, `成交价(USD)`, `成交金额(USD)`, `现金流(USD)`, `交易编号`,
and `状态`. Only rows marked `全部执行` are imported; cancelled or failed orders
are ignored. `买入`/`卖出` map to `buy`/`sell`, and the source transaction id is
kept in the note. The source workbook explicitly excludes commissions,
regulatory fees, and settlement charges, so imported fees and taxes are zero.

Run without database arguments for a validation-only FIFO summary. Supplying
both `--database` and `--account-public-id` atomically replaces that account's
transactions after validation. Always back up the production database first.
- `DELETE /api/auth/guestbook/{id}` is limited to the entry author, moderators,
  and owners.

Backers API:

- `GET /api/auth/backers` is public and returns visible sponsorship records.
- `/api/auth/admin/backers` supports owner-only listing, creation, editing, and deletion.
- Public amounts are stored as integer minor units and displayed with their ISO currency code.
- Run `python manage.py seed-backers` once to add the initial example records.

Investment ledger API:

- `GET /api/auth/investment/portfolio` is public and returns only the two accounts' open holdings and aggregate performance.
- `/api/auth/admin/investment` and its account/transaction routes are owner-only.
- The ledger stores USD transactions, calculates remaining cost and realized P&L with FIFO, and rejects overselling or edits that would invalidate later sells.
- HSBC Trade25 buy brokerage is zero for the configured below-threshold workflow. Sell transactions automatically include the effective SEC fee and FINRA Trading Activity Fee; manual overrides remain available for statement corrections and ADR charges.
- Market quotes are cached for 15 minutes by default. A stale cache or last transaction price is returned when the external quote source is unavailable.
- New buy/sell requests may include a strict `send_email` boolean and a
  `notification_recipients` list. Addresses must already exist in the owner-managed
  notification allowlist; edits, deletes, imports, and non-trade records never send.

Member message API:

- `GET /api/auth/messages` returns the signed-in member's published messages and unread count.
- `PATCH /api/auth/messages/{id}/read` marks an eligible message as read.
- `/api/auth/admin/messages` is owner-only and supports drafts, publishing, editing, and deletion.
- Messages can target every active member or selected user ids. Optional email delivery happens
  only on the first draft-to-published transition, and recipients are delivered individually.

OAuth profile images are stored as trusted HTTPS avatar URLs. User content is
returned as plain JSON; both site clients render it as text rather than HTML.
