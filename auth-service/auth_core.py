from __future__ import annotations

import base64
import hashlib
import hmac
import html
import ipaddress
import json
import os
import re
import secrets
import smtplib
import sqlite3
import ssl
import subprocess
import time
import unicodedata
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, ROUND_UP, Decimal, InvalidOperation
from email.message import EmailMessage
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from argon2.low_level import Type

from oauth_providers import OAuthClient, OAuthIdentity, OAuthProviderError


SERVICE_NAME = "duskrain-auth"
SERVICE_VERSION = "2.7.0"
PASSWORD_MIN_LENGTH = 15
PASSWORD_MAX_LENGTH = 128
EMAIL_MAX_LENGTH = 254
DISPLAY_NAME_MAX_LENGTH = 32
BIO_MAX_LENGTH = 240
LOCATION_MAX_LENGTH = 64
WEBSITE_MAX_LENGTH = 200
GUESTBOOK_BODY_MAX_LENGTH = 500
BACKER_NAME_MAX_LENGTH = 64
BACKER_NOTE_MAX_LENGTH = 160
BACKER_MAX_MINOR = 99_999_999_999
INVESTMENT_NOTE_MAX_LENGTH = 240
INVESTMENT_SYMBOL_MAX_LENGTH = 12
INVESTMENT_QUANTITY_PLACES = 6
INVESTMENT_PRICE_PLACES = 4
INVESTMENT_AMOUNT_PLACES = 2
INVESTMENT_DIVIDEND_PLACES = 6
SITE_MESSAGE_TITLE_MAX_LENGTH = 96
SITE_MESSAGE_BODY_MAX_LENGTH = 3000
SITE_MESSAGE_LINK_MAX_LENGTH = 300
SITE_MESSAGE_EMAIL_MAX_RECIPIENTS = 500
INVESTMENT_TRANSACTION_TYPES = {
    "deposit",
    "withdrawal",
    "buy",
    "sell",
    "dividend",
    "fee",
    "tax",
}
SEC_FEE_RATE = Decimal("0.0000206")
FINRA_TAF_PER_SHARE = Decimal("0.000119")
FINRA_TAF_MIN = Decimal("0.01")
FINRA_TAF_MAX = Decimal("5.95")
TOKEN_BYTES = 32

EMAIL_PATTERN = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,189}$")
COMMON_PASSWORDS = {
    "123456789012345",
    "1234567890123456",
    "123456789012345678",
    "111111111111111",
    "abcdefghijklmnop",
    "administrator",
    "correcthorsebatterystaple",
    "duskrain123456789",
    "iloveyouiloveyou",
    "letmeinletmeinletmein",
    "passwordpassword",
    "password123456",
    "qwertyuiopasdfgh",
    "welcome123456789",
}


def utc_now() -> int:
    return int(time.time())


def env_bool(name: str, default: bool) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Config:
    database_path: Path
    secret: bytes
    base_url: str = "https://duskrain.cn"
    allowed_origin: str = "https://duskrain.cn"
    registration_enabled: bool = True
    require_email_verification: bool = True
    session_seconds: int = 12 * 60 * 60
    remember_seconds: int = 90 * 24 * 60 * 60
    verification_seconds: int = 24 * 60 * 60
    reset_seconds: int = 60 * 60
    smtp_mode: str = "disabled"
    smtp_host: str = ""
    smtp_port: int = 465
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    smtp_ssl: bool = True
    google_client_id: str = ""
    google_client_secret: str = ""
    github_client_id: str = ""
    github_client_secret: str = ""
    oauth_flow_seconds: int = 10 * 60
    quote_cache_seconds: int = 15 * 60
    quote_timeout_seconds: int = 6
    longbridge_overnight_enabled: bool = False
    longbridge_cli_path: str = "/usr/local/bin/longbridge"
    longbridge_home: str = "/var/lib/duskrain-auth"
    argon_memory_cost: int = 19456
    argon_time_cost: int = 2
    argon_parallelism: int = 1

    @classmethod
    def from_env(cls) -> "Config":
        raw_secret = os.environ.get("DUSKRAIN_AUTH_SECRET", "")
        if len(raw_secret) < 32:
            raise RuntimeError("DUSKRAIN_AUTH_SECRET must contain at least 32 characters")

        smtp_mode = os.environ.get("DUSKRAIN_AUTH_MAIL_MODE", "disabled").strip().lower()
        if smtp_mode not in {"disabled", "log", "smtp"}:
            raise RuntimeError("DUSKRAIN_AUTH_MAIL_MODE must be disabled, log, or smtp")

        config = cls(
            database_path=Path(
                os.environ.get(
                    "DUSKRAIN_AUTH_DB",
                    "/var/lib/duskrain-auth/auth.sqlite3",
                )
            ),
            secret=raw_secret.encode("utf-8"),
            base_url=os.environ.get("DUSKRAIN_AUTH_BASE_URL", "https://duskrain.cn").rstrip("/"),
            allowed_origin=os.environ.get(
                "DUSKRAIN_AUTH_ALLOWED_ORIGIN",
                "https://duskrain.cn",
            ).rstrip("/"),
            registration_enabled=env_bool("DUSKRAIN_AUTH_REGISTRATION_ENABLED", True),
            require_email_verification=env_bool(
                "DUSKRAIN_AUTH_REQUIRE_EMAIL_VERIFICATION",
                True,
            ),
            smtp_mode=smtp_mode,
            smtp_host=os.environ.get("DUSKRAIN_AUTH_SMTP_HOST", ""),
            smtp_port=int(os.environ.get("DUSKRAIN_AUTH_SMTP_PORT", "465")),
            smtp_username=os.environ.get("DUSKRAIN_AUTH_SMTP_USERNAME", ""),
            smtp_password=os.environ.get("DUSKRAIN_AUTH_SMTP_PASSWORD", ""),
            smtp_from=os.environ.get("DUSKRAIN_AUTH_SMTP_FROM", ""),
            smtp_ssl=env_bool("DUSKRAIN_AUTH_SMTP_SSL", True),
            google_client_id=os.environ.get("DUSKRAIN_AUTH_GOOGLE_CLIENT_ID", "").strip(),
            google_client_secret=os.environ.get("DUSKRAIN_AUTH_GOOGLE_CLIENT_SECRET", "").strip(),
            github_client_id=os.environ.get("DUSKRAIN_AUTH_GITHUB_CLIENT_ID", "").strip(),
            github_client_secret=os.environ.get("DUSKRAIN_AUTH_GITHUB_CLIENT_SECRET", "").strip(),
            quote_cache_seconds=max(
                60,
                int(os.environ.get("DUSKRAIN_INVESTMENT_QUOTE_CACHE_SECONDS", "900")),
            ),
            quote_timeout_seconds=max(
                2,
                min(15, int(os.environ.get("DUSKRAIN_INVESTMENT_QUOTE_TIMEOUT_SECONDS", "6"))),
            ),
            longbridge_overnight_enabled=env_bool(
                "DUSKRAIN_LONGBRIDGE_OVERNIGHT_ENABLED", False
            ),
            longbridge_cli_path=os.environ.get(
                "DUSKRAIN_LONGBRIDGE_CLI", "/usr/local/bin/longbridge"
            ).strip(),
            longbridge_home=os.environ.get(
                "DUSKRAIN_LONGBRIDGE_HOME", "/var/lib/duskrain-auth"
            ).strip(),
        )

        if config.smtp_mode == "smtp":
            missing = [
                name
                for name, value in {
                    "DUSKRAIN_AUTH_SMTP_HOST": config.smtp_host,
                    "DUSKRAIN_AUTH_SMTP_USERNAME": config.smtp_username,
                    "DUSKRAIN_AUTH_SMTP_PASSWORD": config.smtp_password,
                    "DUSKRAIN_AUTH_SMTP_FROM": config.smtp_from,
                }.items()
                if not value
            ]
            if missing:
                raise RuntimeError(f"missing SMTP settings: {', '.join(missing)}")
        for provider, client_id, client_secret in (
            ("Google", config.google_client_id, config.google_client_secret),
            ("GitHub", config.github_client_id, config.github_client_secret),
        ):
            if bool(client_id) != bool(client_secret):
                raise RuntimeError(f"{provider} OAuth client id and secret must be configured together")
        return config


class AuthError(Exception):
    def __init__(
        self,
        status: int,
        code: str,
        message: str,
        *,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.headers = headers or {}


class Database:
    def __init__(self, path: Path) -> None:
        self.path = path

    def _open(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 10000")
        return connection

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        connection = self._open()
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = self._open()
        try:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute("PRAGMA synchronous = NORMAL")
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    public_id TEXT NOT NULL UNIQUE,
                    email TEXT NOT NULL COLLATE NOCASE UNIQUE,
                    display_name TEXT NOT NULL,
                    avatar_url TEXT NOT NULL DEFAULT '',
                    bio TEXT NOT NULL DEFAULT '',
                    location TEXT NOT NULL DEFAULT '',
                    website_url TEXT NOT NULL DEFAULT '',
                    phone_e164 TEXT NOT NULL DEFAULT '',
                    phone_verified_at INTEGER,
                    password_hash TEXT NOT NULL,
                    status TEXT NOT NULL CHECK (status IN ('pending', 'active', 'disabled')),
                    role TEXT NOT NULL DEFAULT 'member' CHECK (role IN ('member', 'moderator', 'owner')),
                    email_verified_at INTEGER,
                    created_at INTEGER NOT NULL,
                    updated_at INTEGER NOT NULL,
                    password_changed_at INTEGER NOT NULL,
                    last_login_at INTEGER
                );

                CREATE TABLE IF NOT EXISTS sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    token_hash TEXT NOT NULL UNIQUE,
                    created_at INTEGER NOT NULL,
                    last_seen_at INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL,
                    remember INTEGER NOT NULL DEFAULT 0,
                    ip_hash TEXT NOT NULL,
                    user_agent_hash TEXT NOT NULL
                    ,public_id TEXT NOT NULL DEFAULT ''
                    ,device_label TEXT NOT NULL DEFAULT 'Unknown device'
                    ,browser_name TEXT NOT NULL DEFAULT 'Unknown browser'
                    ,os_name TEXT NOT NULL DEFAULT 'Unknown system'
                    ,ip_prefix TEXT NOT NULL DEFAULT ''
                );

                CREATE INDEX IF NOT EXISTS sessions_user_id ON sessions(user_id);
                CREATE INDEX IF NOT EXISTS sessions_expires_at ON sessions(expires_at);

                CREATE TABLE IF NOT EXISTS auth_tokens (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    purpose TEXT NOT NULL CHECK (purpose IN ('verify_email', 'reset_password')),
                    token_hash TEXT NOT NULL UNIQUE,
                    created_at INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL,
                    consumed_at INTEGER
                );

                CREATE INDEX IF NOT EXISTS auth_tokens_lookup
                    ON auth_tokens(purpose, token_hash, expires_at);

                CREATE TABLE IF NOT EXISTS oauth_identities (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    provider TEXT NOT NULL CHECK (provider IN ('google', 'github')),
                    provider_subject TEXT NOT NULL,
                    provider_email TEXT NOT NULL,
                    created_at INTEGER NOT NULL,
                    last_login_at INTEGER NOT NULL,
                    UNIQUE(provider, provider_subject),
                    UNIQUE(user_id, provider)
                );

                CREATE INDEX IF NOT EXISTS oauth_identities_user_id
                    ON oauth_identities(user_id);

                CREATE TABLE IF NOT EXISTS guestbook_entries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    public_id TEXT NOT NULL UNIQUE,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    body TEXT NOT NULL CHECK (length(body) BETWEEN 1 AND 500),
                    created_at INTEGER NOT NULL
                );

                CREATE INDEX IF NOT EXISTS guestbook_entries_created_at
                    ON guestbook_entries(created_at DESC);
                CREATE INDEX IF NOT EXISTS guestbook_entries_user_id
                    ON guestbook_entries(user_id);

                CREATE TABLE IF NOT EXISTS backers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    public_id TEXT NOT NULL UNIQUE,
                    display_name TEXT NOT NULL,
                    amount_minor INTEGER NOT NULL CHECK (amount_minor > 0),
                    currency TEXT NOT NULL CHECK (length(currency) = 3),
                    website_url TEXT NOT NULL DEFAULT '',
                    note TEXT NOT NULL DEFAULT '',
                    display_order INTEGER NOT NULL DEFAULT 100,
                    visible INTEGER NOT NULL DEFAULT 1 CHECK (visible IN (0, 1)),
                    created_at INTEGER NOT NULL,
                    updated_at INTEGER NOT NULL
                );

                CREATE INDEX IF NOT EXISTS backers_public_order
                    ON backers(visible, display_order, created_at);

                CREATE TABLE IF NOT EXISTS investment_accounts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    public_id TEXT NOT NULL UNIQUE,
                    name TEXT NOT NULL,
                    display_order INTEGER NOT NULL DEFAULT 100,
                    created_at INTEGER NOT NULL,
                    updated_at INTEGER NOT NULL
                );

                CREATE TABLE IF NOT EXISTS investment_transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    public_id TEXT NOT NULL UNIQUE,
                    account_id INTEGER NOT NULL REFERENCES investment_accounts(id) ON DELETE RESTRICT,
                    transaction_type TEXT NOT NULL CHECK (
                        transaction_type IN ('deposit', 'withdrawal', 'buy', 'sell', 'dividend', 'fee', 'tax')
                    ),
                    trade_date TEXT NOT NULL,
                    trade_time TEXT NOT NULL DEFAULT '12:00',
                    symbol TEXT NOT NULL DEFAULT '',
                    quantity TEXT NOT NULL DEFAULT '0',
                    unit_price TEXT NOT NULL DEFAULT '0',
                    amount TEXT NOT NULL DEFAULT '0',
                    fee TEXT NOT NULL DEFAULT '0',
                    tax TEXT NOT NULL DEFAULT '0',
                    fee_mode TEXT NOT NULL DEFAULT 'auto' CHECK (fee_mode IN ('auto', 'manual')),
                    note TEXT NOT NULL DEFAULT '',
                    created_at INTEGER NOT NULL,
                    updated_at INTEGER NOT NULL
                );

                CREATE INDEX IF NOT EXISTS investment_transactions_account_date
                    ON investment_transactions(account_id, trade_date, id);
                CREATE INDEX IF NOT EXISTS investment_transactions_symbol
                    ON investment_transactions(symbol, trade_date, id);

                CREATE TABLE IF NOT EXISTS investment_quote_cache (
                    symbol TEXT PRIMARY KEY,
                    price TEXT NOT NULL,
                    previous_close TEXT NOT NULL,
                    history_json TEXT NOT NULL DEFAULT '[]',
                    extended_json TEXT NOT NULL DEFAULT '{}',
                    market_time INTEGER NOT NULL DEFAULT 0,
                    fetched_at INTEGER NOT NULL
                );

                CREATE TABLE IF NOT EXISTS investment_notification_recipients (
                    email TEXT PRIMARY KEY,
                    created_at INTEGER NOT NULL
                );

                CREATE TABLE IF NOT EXISTS site_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    public_id TEXT NOT NULL UNIQUE,
                    author_user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
                    title TEXT NOT NULL,
                    body TEXT NOT NULL,
                    link_url TEXT NOT NULL DEFAULT '',
                    audience TEXT NOT NULL CHECK (audience IN ('all', 'selected')),
                    status TEXT NOT NULL CHECK (status IN ('draft', 'published')),
                    send_email_on_publish INTEGER NOT NULL DEFAULT 0 CHECK (send_email_on_publish IN (0, 1)),
                    published_at INTEGER,
                    email_sent_at INTEGER,
                    email_delivery_count INTEGER NOT NULL DEFAULT 0,
                    created_at INTEGER NOT NULL,
                    updated_at INTEGER NOT NULL
                );

                CREATE INDEX IF NOT EXISTS site_messages_status_published
                    ON site_messages(status, published_at DESC, id DESC);

                CREATE TABLE IF NOT EXISTS site_message_recipients (
                    message_id INTEGER NOT NULL REFERENCES site_messages(id) ON DELETE CASCADE,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    PRIMARY KEY(message_id, user_id)
                );

                CREATE INDEX IF NOT EXISTS site_message_recipients_user
                    ON site_message_recipients(user_id, message_id);

                CREATE TABLE IF NOT EXISTS site_message_reads (
                    message_id INTEGER NOT NULL REFERENCES site_messages(id) ON DELETE CASCADE,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    read_at INTEGER NOT NULL,
                    PRIMARY KEY(message_id, user_id)
                );

                CREATE TABLE IF NOT EXISTS oauth_flows (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    provider TEXT NOT NULL CHECK (provider IN ('google', 'github')),
                    state_hash TEXT NOT NULL UNIQUE,
                    code_verifier TEXT NOT NULL,
                    next_path TEXT NOT NULL,
                    created_at INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL
                    ,link_user_id INTEGER REFERENCES users(id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS oauth_flows_expires_at
                    ON oauth_flows(expires_at);

                CREATE TABLE IF NOT EXISTS rate_limits (
                    scope TEXT NOT NULL,
                    key_hash TEXT NOT NULL,
                    window_started_at INTEGER NOT NULL,
                    request_count INTEGER NOT NULL,
                    PRIMARY KEY(scope, key_hash)
                );

                CREATE TABLE IF NOT EXISTS audit_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
                    event TEXT NOT NULL,
                    ip_hash TEXT NOT NULL,
                    created_at INTEGER NOT NULL,
                    detail TEXT NOT NULL DEFAULT ''
                );

                CREATE INDEX IF NOT EXISTS audit_events_created_at ON audit_events(created_at);
                """
            )
            user_columns = {
                str(row["name"])
                for row in connection.execute("PRAGMA table_info(users)").fetchall()
            }
            if "avatar_url" not in user_columns:
                connection.execute(
                    "ALTER TABLE users ADD COLUMN avatar_url TEXT NOT NULL DEFAULT ''"
                )
            for column, declaration in (
                ("bio", "TEXT NOT NULL DEFAULT ''"),
                ("location", "TEXT NOT NULL DEFAULT ''"),
                ("website_url", "TEXT NOT NULL DEFAULT ''"),
                ("phone_e164", "TEXT NOT NULL DEFAULT ''"),
                ("phone_verified_at", "INTEGER"),
            ):
                if column not in user_columns:
                    connection.execute(f"ALTER TABLE users ADD COLUMN {column} {declaration}")

            session_columns = {
                str(row["name"])
                for row in connection.execute("PRAGMA table_info(sessions)").fetchall()
            }
            for column, declaration in (
                ("public_id", "TEXT NOT NULL DEFAULT ''"),
                ("device_label", "TEXT NOT NULL DEFAULT 'Unknown device'"),
                ("browser_name", "TEXT NOT NULL DEFAULT 'Unknown browser'"),
                ("os_name", "TEXT NOT NULL DEFAULT 'Unknown system'"),
                ("ip_prefix", "TEXT NOT NULL DEFAULT ''"),
            ):
                if column not in session_columns:
                    connection.execute(f"ALTER TABLE sessions ADD COLUMN {column} {declaration}")
            for row in connection.execute("SELECT id FROM sessions WHERE public_id = ''").fetchall():
                connection.execute(
                    "UPDATE sessions SET public_id = ? WHERE id = ?",
                    (str(uuid.uuid4()), row["id"]),
                )
            connection.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS sessions_public_id ON sessions(public_id)"
            )

            oauth_flow_columns = {
                str(row["name"])
                for row in connection.execute("PRAGMA table_info(oauth_flows)").fetchall()
            }
            if "link_user_id" not in oauth_flow_columns:
                connection.execute(
                    "ALTER TABLE oauth_flows ADD COLUMN link_user_id INTEGER REFERENCES users(id) ON DELETE CASCADE"
                )
            investment_transaction_columns = {
                str(row["name"])
                for row in connection.execute("PRAGMA table_info(investment_transactions)").fetchall()
            }
            if "trade_time" not in investment_transaction_columns:
                connection.execute(
                    "ALTER TABLE investment_transactions ADD COLUMN trade_time TEXT NOT NULL DEFAULT '12:00'"
                )
            investment_quote_columns = {
                str(row["name"])
                for row in connection.execute("PRAGMA table_info(investment_quote_cache)").fetchall()
            }
            if "extended_json" not in investment_quote_columns:
                connection.execute(
                    "ALTER TABLE investment_quote_cache ADD COLUMN extended_json TEXT NOT NULL DEFAULT '{}'"
                )
            connection.execute(
                "UPDATE users SET avatar_url = ("
                "SELECT 'https://avatars.githubusercontent.com/u/' || provider_subject || '?v=4' "
                "FROM oauth_identities WHERE oauth_identities.user_id = users.id "
                "AND provider = 'github' LIMIT 1"
                ") WHERE avatar_url = '' AND EXISTS ("
                "SELECT 1 FROM oauth_identities WHERE oauth_identities.user_id = users.id "
                "AND provider = 'github'"
                ")"
            )
            account_count = int(
                connection.execute("SELECT COUNT(*) FROM investment_accounts").fetchone()[0]
            )
            if account_count == 0:
                now = utc_now()
                connection.executemany(
                    "INSERT INTO investment_accounts(public_id, name, display_order, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (
                        (str(uuid.uuid4()), "HSBC Trade25 · A", 10, now, now),
                        (str(uuid.uuid4()), "HSBC Trade25 · B", 20, now, now),
                    ),
                )
            connection.execute("PRAGMA optimize")
            connection.commit()
        finally:
            connection.close()
        self.path.chmod(0o600)


class PasswordManager:
    def __init__(self, config: Config) -> None:
        self.hasher = PasswordHasher(
            time_cost=config.argon_time_cost,
            memory_cost=config.argon_memory_cost,
            parallelism=config.argon_parallelism,
            hash_len=32,
            salt_len=16,
            type=Type.ID,
        )
        self.dummy_hash = self.hasher.hash(secrets.token_urlsafe(32))

    def validate(self, password: Any, *, email: str = "") -> str:
        if not isinstance(password, str):
            raise AuthError(400, "invalid_password", "请输入有效密码。")
        if len(password) < PASSWORD_MIN_LENGTH:
            raise AuthError(
                400,
                "password_too_short",
                f"密码至少需要 {PASSWORD_MIN_LENGTH} 个字符。",
            )
        if len(password) > PASSWORD_MAX_LENGTH:
            raise AuthError(
                400,
                "password_too_long",
                f"密码不能超过 {PASSWORD_MAX_LENGTH} 个字符。",
            )
        if any(unicodedata.category(character) == "Cc" for character in password):
            raise AuthError(400, "invalid_password", "密码不能包含控制字符。")

        folded = password.casefold().strip()
        local_part = email.partition("@")[0].casefold()
        if (
            folded in COMMON_PASSWORDS
            or (local_part and len(local_part) >= 4 and local_part in folded)
            or len(set(folded)) <= 3
        ):
            raise AuthError(
                400,
                "password_too_common",
                "这个密码过于常见或容易猜测，请换一个更长的密码短语。",
            )
        return password

    def hash(self, password: str) -> str:
        return self.hasher.hash(password)

    def verify(self, encoded_hash: str | None, password: str) -> bool:
        candidate = encoded_hash or self.dummy_hash
        try:
            return bool(self.hasher.verify(candidate, password)) and encoded_hash is not None
        except (VerifyMismatchError, VerificationError, InvalidHashError):
            return False

    def needs_rehash(self, encoded_hash: str) -> bool:
        try:
            return self.hasher.check_needs_rehash(encoded_hash)
        except (VerificationError, InvalidHashError):
            return True


class Mailer:
    def __init__(self, config: Config) -> None:
        self.config = config

    @property
    def available(self) -> bool:
        return self.config.smtp_mode in {"log", "smtp"}

    def send_verification(self, recipient: str, display_name: str, token: str) -> None:
        link = f"{self.config.base_url}/login/?verify={token}"
        self._send(
            recipient,
            "验证你的 DuskRain 邮箱",
            display_name,
            "验证邮箱",
            "完成邮箱验证后即可登录、留言和回复。这个链接将在 24 小时后失效。",
            link,
        )

    def send_password_reset(self, recipient: str, display_name: str, token: str) -> None:
        link = f"{self.config.base_url}/login/?reset={token}"
        self._send(
            recipient,
            "重置你的 DuskRain 密码",
            display_name,
            "重置密码",
            "有人为这个邮箱申请了密码重置。若不是你本人操作，可以忽略这封邮件。链接将在 1 小时后失效。",
            link,
        )

    def send_investment_trade(
        self, recipients: list[str], account_name: str, transaction: dict[str, Any]
    ) -> dict[str, int]:
        if self.config.smtp_mode == "disabled":
            raise RuntimeError("mail delivery is disabled")
        action = "买入" if transaction["transaction_type"] == "buy" else "卖出"
        symbol = str(transaction["symbol"])
        quantity = str(transaction["quantity"]).rstrip("0").rstrip(".")
        unit_price = Decimal(str(transaction["unit_price"]))
        gross = Decimal(str(transaction["quantity"])) * unit_price
        fee = Decimal(str(transaction["fee"]))
        tax = Decimal(str(transaction["tax"]))
        subject = f"DuskRain 投资操作通知｜{action} {symbol} × {quantity} 股"
        if self.config.smtp_mode == "log":
            print(f"investment mail recipients={len(recipients)} subject={subject!r}")
            return {"delivered": len(recipients), "failed": 0}

        fields = [
            ("执行账户", account_name),
            ("操作名称", action),
            ("股票", symbol),
            ("数量", f"{quantity} 股"),
            ("成交单价", f"${unit_price:,.4f}"),
            ("成交金额", f"${gross:,.2f}"),
            ("手续费", f"${fee:,.2f}"),
            ("税费", f"${tax:,.2f}"),
            (
                "成交时间",
                f"{transaction['trade_date']} "
                f"{transaction.get('trade_time') or datetime.now(timezone(timedelta(hours=8))).strftime('%H:%M')}",
            ),
        ]
        plain_rows = "\n".join(f"{label}：{value}" for label, value in fields)
        html_rows = "".join(
            '<tr><td style="padding:11px 0;color:#64748b;border-bottom:1px solid #e2e8f0;width:34%">{}</td>'
            '<td style="padding:11px 0;color:#142238;font-weight:700;border-bottom:1px solid #e2e8f0">{}</td></tr>'.format(
                html.escape(label), html.escape(value)
            )
            for label, value in fields
        )
        messages: list[EmailMessage] = []
        failed = 0
        accent = "#007a9d" if action == "买入" else "#c56a20"
        for recipient in recipients:
            try:
                message = EmailMessage()
                message["Subject"] = subject
                message["From"] = self.config.smtp_from
                message["To"] = recipient
                message.set_content(
                    f"DuskRain 投资操作通知\n\n{plain_rows}\n\n公开持仓：{self.config.base_url}/account/investment/"
                )
                message.add_alternative(
                    """<!doctype html><html lang="zh-CN"><body style="margin:0;background:#eef3f7;font-family:Arial,'Microsoft YaHei',sans-serif;color:#142238">
                <div style="padding:40px 16px"><div style="max-width:600px;margin:auto;background:#fff;border:1px solid #cbd5e1;border-radius:18px;overflow:hidden;box-shadow:0 18px 50px rgba(20,34,56,.09)">
                  <div style="padding:22px 30px;background:#142238;color:#fff"><table role="presentation" style="width:100%"><tr><td><img src="https://duskrain.cn/black-hole/assets/logo.webp" alt="DuskRain" width="42" height="42" style="vertical-align:middle;border-radius:10px"><strong style="margin-left:12px;font-size:18px;vertical-align:middle">DuskRain</strong></td><td style="text-align:right;color:#91a6bf;font-size:11px;letter-spacing:.12em">TRADE NOTICE</td></tr></table></div>
                  <div style="height:4px;background:{accent}"></div>
                  <div style="padding:34px 30px 30px"><p style="margin:0 0 8px;color:{accent};font-size:11px;letter-spacing:.16em;font-weight:700">INVESTMENT ACTIVITY</p>
                    <h1 style="margin:0;font-size:30px;line-height:1.25">{action} {symbol}</h1>
                    <p style="margin:10px 0 24px;color:#42566f;line-height:1.7">操作已成功写入 DuskRain FIFO 投资账本，以下为本次成交摘要。</p>
                    <div style="padding:18px 20px;margin-bottom:18px;border-radius:13px;background:#f4f8fa;border-left:4px solid {accent}"><span style="display:block;color:#64748b;font-size:11px">成交金额</span><strong style="display:block;margin-top:5px;color:#142238;font-size:25px">{gross}</strong></div>
                    <table role="presentation" style="width:100%;border-collapse:collapse;font-size:14px">{rows}</table>
                    <p style="margin:28px 0 0"><a href="{link}" style="display:inline-block;padding:13px 19px;border-radius:10px;background:{accent};color:#fff;text-decoration:none;font-weight:700">查看公开持仓</a></p>
                    <p style="margin:22px 0 0;color:#94a3b8;font-size:10px;word-break:break-all">流水编号：{transaction_id}</p>
                  </div>
                  <div style="padding:18px 30px;background:#f8fafc;border-top:1px solid #e2e8f0;color:#64748b;font-size:11px;line-height:1.7">此邮件仅用于记录投资操作，不构成投资建议。收件地址由站点所有者在后台配置。</div>
                </div></div></body></html>""".format(
                    accent=accent,
                    action=html.escape(action),
                    symbol=html.escape(symbol),
                    gross=html.escape(f"${gross:,.2f}"),
                    rows=html_rows,
                    link=html.escape(f"{self.config.base_url}/account/investment/", quote=True),
                    transaction_id=html.escape(str(transaction.get("id") or "—")),
                ),
                    subtype="html",
                )
                messages.append(message)
            except Exception:
                failed += 1
        delivery = self._deliver_batch(messages)
        return {
            "delivered": int(delivery["delivered"]),
            "failed": failed + int(delivery["failed"]),
        }

    def send_site_message(
        self,
        recipients: list[tuple[str, str]],
        title: str,
        body: str,
        link_url: str,
    ) -> dict[str, int]:
        if self.config.smtp_mode == "disabled":
            return {"delivered": 0, "failed": len(recipients)}
        if self.config.smtp_mode == "log":
            print(f"site message recipients={len(recipients)} title={title!r}")
            return {"delivered": len(recipients), "failed": 0}
        messages: list[EmailMessage] = []
        failed = 0
        destination = link_url or f"{self.config.base_url}/account/#messages"
        if destination.startswith("/"):
            destination = f"{self.config.base_url}{destination}"
        safe_body = html.escape(body).replace("\n", "<br>")
        for recipient, display_name in recipients:
            try:
                message = EmailMessage()
                message["Subject"] = f"DuskRain 站内信｜{title}"
                message["From"] = self.config.smtp_from
                message["To"] = recipient
                message.set_content(
                    f"{display_name}，你好。\n\n{title}\n\n{body}\n\n查看站内信：{self.config.base_url}/account/#messages"
                )
                message.add_alternative(
                    """<!doctype html><html lang="zh-CN"><body style="margin:0;background:#eef3f7;font-family:Arial,'Microsoft YaHei',sans-serif;color:#142238">
                <div style="padding:40px 16px"><div style="max-width:600px;margin:auto;background:#fff;border:1px solid #cbd5e1;border-radius:18px;overflow:hidden;box-shadow:0 18px 50px rgba(20,34,56,.09)">
                  <div style="padding:22px 30px;background:#142238;color:#fff"><img src="https://duskrain.cn/black-hole/assets/logo.webp" alt="DuskRain" width="42" height="42" style="vertical-align:middle;border-radius:10px"><strong style="margin-left:12px;font-size:18px;vertical-align:middle">DuskRain</strong></div>
                  <div style="height:4px;background:#007a9d"></div><div style="padding:34px 30px"><p style="margin:0 0 8px;color:#007a9d;font-size:11px;letter-spacing:.16em;font-weight:700">MEMBER MESSAGE</p>
                    <h1 style="margin:0 0 18px;font-size:28px;line-height:1.35">{title}</h1><p style="margin:0;color:#42566f;line-height:1.9;font-size:14px">{body}</p>
                    <p style="margin:28px 0 0"><a href="{destination}" style="display:inline-block;padding:13px 19px;border-radius:10px;background:#007a9d;color:#fff;text-decoration:none;font-weight:700">查看站内信</a></p>
                  </div><div style="padding:18px 30px;background:#f8fafc;border-top:1px solid #e2e8f0;color:#64748b;font-size:11px;line-height:1.7">你收到此邮件，是因为 DuskRain 站点所有者选择了“同时发送邮件”。</div>
                </div></div></body></html>""".format(
                    title=html.escape(title),
                    body=safe_body,
                    destination=html.escape(destination, quote=True),
                ),
                    subtype="html",
                )
                messages.append(message)
            except Exception:
                failed += 1
        delivery = self._deliver_batch(messages)
        return {
            "delivered": int(delivery["delivered"]),
            "failed": failed + int(delivery["failed"]),
        }

    def _deliver_batch(self, messages: list[EmailMessage]) -> dict[str, int]:
        if not messages:
            return {"delivered": 0, "failed": 0}
        delivered = 0
        failed = 0
        context = ssl.create_default_context()
        try:
            if self.config.smtp_ssl:
                client_context = smtplib.SMTP_SSL(
                    self.config.smtp_host,
                    self.config.smtp_port,
                    timeout=15,
                    context=context,
                )
            else:
                client_context = smtplib.SMTP(
                    self.config.smtp_host,
                    self.config.smtp_port,
                    timeout=15,
                )
            with client_context as client:
                if not self.config.smtp_ssl:
                    client.ehlo()
                    client.starttls(context=context)
                    client.ehlo()
                client.login(self.config.smtp_username, self.config.smtp_password)
                for message in messages:
                    try:
                        client.send_message(message)
                        delivered += 1
                    except Exception:
                        failed += 1
        except Exception:
            failed += len(messages) - delivered - failed
        return {"delivered": delivered, "failed": failed}

    def _deliver(self, message: EmailMessage) -> None:
        context = ssl.create_default_context()
        if self.config.smtp_ssl:
            with smtplib.SMTP_SSL(self.config.smtp_host, self.config.smtp_port, timeout=15, context=context) as client:
                client.login(self.config.smtp_username, self.config.smtp_password)
                client.send_message(message)
        else:
            with smtplib.SMTP(self.config.smtp_host, self.config.smtp_port, timeout=15) as client:
                client.ehlo()
                client.starttls(context=context)
                client.ehlo()
                client.login(self.config.smtp_username, self.config.smtp_password)
                client.send_message(message)

    def _send(
        self,
        recipient: str,
        subject: str,
        display_name: str,
        action: str,
        explanation: str,
        link: str,
    ) -> None:
        if self.config.smtp_mode == "disabled":
            raise RuntimeError("mail delivery is disabled")
        if self.config.smtp_mode == "log":
            print(f"mail recipient={recipient!r} subject={subject!r} link={link!r}")
            return

        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = self.config.smtp_from
        message["To"] = recipient
        message.set_content(
            f"{display_name}，你好。\n\n{explanation}\n\n{action}：{link}\n\nDuskRain"
        )
        safe_name = html.escape(display_name)
        safe_explanation = html.escape(explanation)
        safe_link = html.escape(link, quote=True)
        message.add_alternative(
            """
            <!doctype html><html lang="zh-CN"><body style="margin:0;background:#07090d;color:#f5f7fb;font-family:Arial,'Microsoft YaHei',sans-serif">
              <div style="max-width:560px;margin:0 auto;padding:48px 24px">
                <p style="font-size:12px;letter-spacing:.16em;color:#8aa0be">DUSKRAIN ACCOUNT</p>
                <h1 style="font-size:30px;margin:22px 0 14px">{action}</h1>
                <p style="line-height:1.8;color:#b9c4d3">{name}，你好。<br>{explanation}</p>
                <p style="margin:30px 0"><a href="{link}" style="display:inline-block;padding:14px 20px;border-radius:12px;background:#e9f3ff;color:#111820;text-decoration:none;font-weight:700">{action}</a></p>
                <p style="font-size:12px;line-height:1.7;color:#77859a;word-break:break-all">若按钮无法打开，请复制：{link}</p>
              </div>
            </body></html>
            """.format(
                action=html.escape(action),
                name=safe_name,
                explanation=safe_explanation,
                link=safe_link,
            ),
            subtype="html",
        )

        self._deliver(message)


class MemoryMailer(Mailer):
    def __init__(self, config: Config) -> None:
        super().__init__(config)
        self.messages: list[dict[str, str]] = []

    @property
    def available(self) -> bool:
        return True

    def send_verification(self, recipient: str, display_name: str, token: str) -> None:
        self.messages.append(
            {"type": "verify_email", "recipient": recipient, "token": token}
        )

    def send_password_reset(self, recipient: str, display_name: str, token: str) -> None:
        self.messages.append(
            {"type": "reset_password", "recipient": recipient, "token": token}
        )

    def send_investment_trade(
        self, recipients: list[str], account_name: str, transaction: dict[str, Any]
    ) -> dict[str, int]:
        self.messages.append({
            "type": "investment_trade",
            "recipients": ",".join(recipients),
            "account_name": account_name,
            "transaction_type": str(transaction["transaction_type"]),
            "symbol": str(transaction["symbol"]),
        })
        return {"delivered": len(recipients), "failed": 0}

    def send_site_message(
        self,
        recipients: list[tuple[str, str]],
        title: str,
        body: str,
        link_url: str,
    ) -> dict[str, int]:
        self.messages.append({
            "type": "site_message",
            "recipients": ",".join(recipient for recipient, _ in recipients),
            "title": title,
        })
        return {"delivered": len(recipients), "failed": 0}


class AuthService:
    def __init__(
        self,
        config: Config,
        *,
        mailer: Mailer | None = None,
        oauth_client: OAuthClient | None = None,
    ) -> None:
        self.config = config
        self.database = Database(config.database_path)
        self.database.initialize()
        self.passwords = PasswordManager(config)
        self.mailer = mailer or Mailer(config)
        self.oauth_client = oauth_client or OAuthClient(config)

    def keyed_hash(self, namespace: str, value: str) -> str:
        return hmac.new(
            self.config.secret,
            f"{namespace}\0{value}".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

    def normalize_email(self, raw_email: Any) -> str:
        if not isinstance(raw_email, str):
            raise AuthError(400, "invalid_email", "请输入有效邮箱。")
        email = raw_email.strip().casefold()
        if len(email) > EMAIL_MAX_LENGTH or not EMAIL_PATTERN.fullmatch(email):
            raise AuthError(400, "invalid_email", "请输入有效邮箱。")
        local, separator, domain = email.partition("@")
        if not separator or "." not in domain or domain.startswith(".") or domain.endswith("."):
            raise AuthError(400, "invalid_email", "请输入有效邮箱。")
        return f"{local}@{domain}"

    def normalize_display_name(self, raw_name: Any) -> str:
        if not isinstance(raw_name, str):
            raise AuthError(400, "invalid_display_name", "请输入公开昵称。")
        name = " ".join(raw_name.strip().split())
        if not 2 <= len(name) <= DISPLAY_NAME_MAX_LENGTH:
            raise AuthError(
                400,
                "invalid_display_name",
                f"昵称长度需要在 2 到 {DISPLAY_NAME_MAX_LENGTH} 个字符之间。",
            )
        if any(unicodedata.category(character).startswith("C") for character in name):
            raise AuthError(400, "invalid_display_name", "昵称包含无效字符。")
        return name

    def normalize_avatar_url(self, raw_url: Any) -> str:
        if not isinstance(raw_url, str) or len(raw_url) > 2048:
            return ""
        try:
            parsed = urlsplit(raw_url.strip())
        except ValueError:
            return ""
        hostname = (parsed.hostname or "").lower()
        trusted = hostname == "avatars.githubusercontent.com" or hostname.endswith(
            ".googleusercontent.com"
        )
        if parsed.scheme != "https" or not trusted or parsed.username or parsed.password:
            return ""
        return parsed.geturl()

    def normalize_optional_text(self, raw_value: Any, *, maximum: int, field: str) -> str:
        if raw_value is None:
            return ""
        if not isinstance(raw_value, str):
            raise AuthError(400, f"invalid_{field}", "资料格式无效。")
        value = " ".join(raw_value.strip().split())
        if len(value) > maximum or any(
            unicodedata.category(character).startswith("C") for character in value
        ):
            raise AuthError(400, f"invalid_{field}", "资料内容过长或包含无效字符。")
        return value

    def normalize_website_url(self, raw_url: Any) -> str:
        value = self.normalize_optional_text(raw_url, maximum=WEBSITE_MAX_LENGTH, field="website")
        if not value:
            return ""
        try:
            parsed = urlsplit(value)
        except ValueError as error:
            raise AuthError(400, "invalid_website", "请输入有效的个人网站地址。") from error
        if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
            raise AuthError(400, "invalid_website", "个人网站必须是完整的 http 或 https 地址。")
        return parsed.geturl()

    @staticmethod
    def _device_details(user_agent: str) -> tuple[str, str, str]:
        value = user_agent[:512]
        if "Edg/" in value:
            browser = "Microsoft Edge"
        elif "OPR/" in value or "Opera/" in value:
            browser = "Opera"
        elif "Chrome/" in value or "CriOS/" in value:
            browser = "Google Chrome"
        elif "Firefox/" in value or "FxiOS/" in value:
            browser = "Firefox"
        elif "Safari/" in value:
            browser = "Safari"
        else:
            browser = "Unknown browser"

        if "iPhone" in value or "iPad" in value:
            system = "iOS / iPadOS"
            kind = "Mobile device"
        elif "Android" in value:
            system = "Android"
            kind = "Mobile device"
        elif "Windows" in value:
            system = "Windows"
            kind = "Computer"
        elif "Mac OS X" in value or "Macintosh" in value:
            system = "macOS"
            kind = "Computer"
        elif "Linux" in value:
            system = "Linux"
            kind = "Computer"
        else:
            system = "Unknown system"
            kind = "Device"
        return f"{browser} on {system}", browser, system

    @staticmethod
    def _masked_ip(ip: str) -> str:
        try:
            address = ipaddress.ip_address(ip)
        except ValueError:
            return ""
        if isinstance(address, ipaddress.IPv4Address):
            network = ipaddress.ip_network(f"{address}/24", strict=False)
        else:
            network = ipaddress.ip_network(f"{address}/64", strict=False)
        return str(network)

    def normalize_guestbook_body(self, raw_body: Any) -> str:
        if not isinstance(raw_body, str):
            raise AuthError(400, "invalid_guestbook_body", "请输入留言内容。")
        body = raw_body.replace("\r\n", "\n").replace("\r", "\n").strip()
        if not body:
            raise AuthError(400, "invalid_guestbook_body", "请输入留言内容。")
        if len(body) > GUESTBOOK_BODY_MAX_LENGTH:
            raise AuthError(
                400,
                "guestbook_body_too_long",
                f"留言不能超过 {GUESTBOOK_BODY_MAX_LENGTH} 个字符。",
            )
        if any(
            unicodedata.category(character).startswith("C") and character not in {"\n", "\t"}
            for character in body
        ):
            raise AuthError(400, "invalid_guestbook_body", "留言包含无效字符。")
        return body

    def normalize_backer_payload(self, payload: dict[str, Any]) -> dict[str, Any]:
        name = self.normalize_optional_text(
            payload.get("display_name"),
            maximum=BACKER_NAME_MAX_LENGTH,
            field="backer_name",
        )
        if not name:
            raise AuthError(400, "invalid_backer_name", "请输入支持者名称。")

        raw_currency = payload.get("currency")
        currency = str(raw_currency or "").strip().upper()
        if not re.fullmatch(r"[A-Z]{3}", currency):
            raise AuthError(400, "invalid_backer_currency", "币种必须使用三位代码，例如 CNY 或 USD。")

        try:
            amount = Decimal(str(payload.get("amount", "")).strip())
        except (InvalidOperation, ValueError):
            raise AuthError(400, "invalid_backer_amount", "请输入有效的赞助金额。") from None
        if not amount.is_finite() or amount <= 0 or amount.as_tuple().exponent < -2:
            raise AuthError(400, "invalid_backer_amount", "金额必须大于零，并且最多保留两位小数。")
        amount_minor = int(amount * 100)
        if amount_minor > BACKER_MAX_MINOR:
            raise AuthError(400, "invalid_backer_amount", "赞助金额超出可保存范围。")

        raw_order = payload.get("display_order", 100)
        if isinstance(raw_order, bool):
            raise AuthError(400, "invalid_backer_order", "排序值无效。")
        try:
            display_order = int(raw_order)
        except (TypeError, ValueError):
            raise AuthError(400, "invalid_backer_order", "排序值无效。") from None
        if not 0 <= display_order <= 100_000:
            raise AuthError(400, "invalid_backer_order", "排序值需要在 0 到 100000 之间。")

        visible = payload.get("visible", True)
        if not isinstance(visible, bool):
            raise AuthError(400, "invalid_backer_visibility", "显示状态无效。")

        return {
            "display_name": name,
            "amount_minor": amount_minor,
            "currency": currency,
            "website_url": self.normalize_website_url(payload.get("website_url")),
            "note": self.normalize_optional_text(
                payload.get("note"),
                maximum=BACKER_NOTE_MAX_LENGTH,
                field="backer_note",
            ),
            "display_order": display_order,
            "visible": int(visible),
        }

    def rate_limit(
        self,
        scope: str,
        key: str,
        *,
        limit: int,
        window_seconds: int,
    ) -> None:
        now = utc_now()
        window_start = now - (now % window_seconds)
        key_hash = self.keyed_hash("rate", key)
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT window_started_at, request_count FROM rate_limits WHERE scope = ? AND key_hash = ?",
                (scope, key_hash),
            ).fetchone()
            if row is None or row["window_started_at"] != window_start:
                count = 1
                connection.execute(
                    "INSERT INTO rate_limits(scope, key_hash, window_started_at, request_count) VALUES (?, ?, ?, ?) "
                    "ON CONFLICT(scope, key_hash) DO UPDATE SET window_started_at = excluded.window_started_at, request_count = excluded.request_count",
                    (scope, key_hash, window_start, count),
                )
            else:
                count = int(row["request_count"]) + 1
                connection.execute(
                    "UPDATE rate_limits SET request_count = ? WHERE scope = ? AND key_hash = ?",
                    (count, scope, key_hash),
                )
        if count > limit:
            retry_after = max(1, window_start + window_seconds - now)
            raise AuthError(
                429,
                "rate_limited",
                "操作过于频繁，请稍后再试。",
                headers={"Retry-After": str(retry_after)},
            )

    def audit(
        self,
        event: str,
        ip: str,
        *,
        user_id: int | None = None,
        detail: str = "",
    ) -> None:
        with self.database.connect() as connection:
            connection.execute(
                "INSERT INTO audit_events(user_id, event, ip_hash, created_at, detail) VALUES (?, ?, ?, ?, ?)",
                (
                    user_id,
                    event[:64],
                    self.keyed_hash("ip", ip),
                    utc_now(),
                    detail[:160],
                ),
            )

    def issue_token(self, user_id: int, purpose: str, lifetime: int) -> str:
        raw_token = secrets.token_urlsafe(TOKEN_BYTES)
        token_hash = self.keyed_hash("auth-token", raw_token)
        now = utc_now()
        with self.database.connect() as connection:
            connection.execute(
                "DELETE FROM auth_tokens WHERE user_id = ? AND purpose = ?",
                (user_id, purpose),
            )
            connection.execute(
                "INSERT INTO auth_tokens(user_id, purpose, token_hash, created_at, expires_at) VALUES (?, ?, ?, ?, ?)",
                (user_id, purpose, token_hash, now, now + lifetime),
            )
        return raw_token

    def register(self, payload: dict[str, Any], *, ip: str) -> dict[str, Any]:
        if not self.config.registration_enabled:
            raise AuthError(503, "registration_disabled", "账户注册暂未开放。")
        if self.config.require_email_verification and not self.mailer.available:
            raise AuthError(
                503,
                "email_service_unavailable",
                "邮件服务尚未配置，暂时无法创建账户。",
            )

        email = self.normalize_email(payload.get("email"))
        display_name = self.normalize_display_name(payload.get("display_name"))
        password = self.passwords.validate(payload.get("password"), email=email)
        self.rate_limit("register-ip", ip, limit=5, window_seconds=60 * 60)
        self.rate_limit("register-email", email, limit=3, window_seconds=60 * 60)
        now = utc_now()

        with self.database.connect() as connection:
            existing = connection.execute(
                "SELECT * FROM users WHERE email = ?",
                (email,),
            ).fetchone()

        if existing is None:
            password_hash = self.passwords.hash(password)
            status = "pending" if self.config.require_email_verification else "active"
            with self.database.connect() as connection:
                cursor = connection.execute(
                    "INSERT INTO users(public_id, email, display_name, password_hash, status, email_verified_at, created_at, updated_at, password_changed_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        str(uuid.uuid4()),
                        email,
                        display_name,
                        password_hash,
                        status,
                        None if status == "pending" else now,
                        now,
                        now,
                        now,
                    ),
                )
                user_id = int(cursor.lastrowid)
            self.audit("register", ip, user_id=user_id)
            if status == "pending":
                token = self.issue_token(
                    user_id,
                    "verify_email",
                    self.config.verification_seconds,
                )
                try:
                    self.mailer.send_verification(email, display_name, token)
                except Exception as error:
                    self.audit("verification_mail_failed", ip, user_id=user_id)
                    raise AuthError(
                        503,
                        "email_delivery_failed",
                        "验证邮件暂时无法发送，请稍后重试。",
                    ) from error
        elif existing["status"] == "pending" and self.mailer.available:
            token = self.issue_token(
                int(existing["id"]),
                "verify_email",
                self.config.verification_seconds,
            )
            try:
                self.mailer.send_verification(
                    str(existing["email"]),
                    str(existing["display_name"]),
                    token,
                )
            except Exception:
                self.audit(
                    "verification_mail_failed",
                    ip,
                    user_id=int(existing["id"]),
                )

        return {
            "ok": True,
            "message": "如果邮箱可用于注册，你会收到一封验证邮件。",
        }

    def verify_email(
        self,
        raw_token: Any,
        *,
        ip: str,
        user_agent: str,
    ) -> tuple[dict[str, Any], str]:
        if not isinstance(raw_token, str) or not 20 <= len(raw_token) <= 256:
            raise AuthError(400, "invalid_token", "验证链接无效或已过期。")
        token_hash = self.keyed_hash("auth-token", raw_token)
        now = utc_now()
        with self.database.connect() as connection:
            token = connection.execute(
                "SELECT auth_tokens.id AS token_id, users.* FROM auth_tokens "
                "JOIN users ON users.id = auth_tokens.user_id "
                "WHERE auth_tokens.purpose = 'verify_email' AND auth_tokens.token_hash = ? "
                "AND auth_tokens.consumed_at IS NULL AND auth_tokens.expires_at > ?",
                (token_hash, now),
            ).fetchone()
            if token is None:
                raise AuthError(400, "invalid_token", "验证链接无效或已过期。")
            connection.execute(
                "UPDATE auth_tokens SET consumed_at = ? WHERE id = ?",
                (now, token["token_id"]),
            )
            connection.execute(
                "UPDATE users SET status = 'active', email_verified_at = COALESCE(email_verified_at, ?), updated_at = ? WHERE id = ?",
                (now, now, token["id"]),
            )
        self.audit("email_verified", ip, user_id=int(token["id"]))
        session_token = self.create_session(
            int(token["id"]),
            ip=ip,
            user_agent=user_agent,
            remember=False,
        )
        return {"ok": True, "message": "邮箱验证完成，已经为你登录。"}, session_token

    def login(
        self,
        payload: dict[str, Any],
        *,
        ip: str,
        user_agent: str,
    ) -> tuple[dict[str, Any], str, bool]:
        email = self.normalize_email(payload.get("email"))
        password = payload.get("password")
        if not isinstance(password, str) or len(password) > PASSWORD_MAX_LENGTH:
            password = ""
        remember = payload.get("remember") is True
        self.rate_limit("login-ip", ip, limit=20, window_seconds=15 * 60)
        self.rate_limit("login-email", email, limit=10, window_seconds=15 * 60)

        with self.database.connect() as connection:
            user = connection.execute(
                "SELECT * FROM users WHERE email = ?",
                (email,),
            ).fetchone()

        valid = self.passwords.verify(
            str(user["password_hash"]) if user is not None else None,
            password,
        )
        if user is None or not valid or user["status"] == "disabled":
            self.audit("login_failed", ip, user_id=int(user["id"]) if user else None)
            raise AuthError(401, "invalid_credentials", "邮箱或密码不正确。")
        if user["status"] != "active":
            self.audit("login_unverified", ip, user_id=int(user["id"]))
            raise AuthError(403, "email_not_verified", "请先完成邮箱验证。")

        now = utc_now()
        with self.database.connect() as connection:
            if self.passwords.needs_rehash(str(user["password_hash"])):
                connection.execute(
                    "UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?",
                    (self.passwords.hash(password), now, user["id"]),
                )
            connection.execute(
                "UPDATE users SET last_login_at = ?, updated_at = ? WHERE id = ?",
                (now, now, user["id"]),
            )
        session_token = self.create_session(
            int(user["id"]),
            ip=ip,
            user_agent=user_agent,
            remember=remember,
        )
        self.audit("login_succeeded", ip, user_id=int(user["id"]))
        return {
            "authenticated": True,
            "user": self.user_payload(user),
        }, session_token, remember

    def request_password_reset(self, payload: dict[str, Any], *, ip: str) -> dict[str, Any]:
        if not self.mailer.available:
            raise AuthError(
                503,
                "email_service_unavailable",
                "邮件服务尚未配置，暂时无法重置密码。",
            )
        email = self.normalize_email(payload.get("email"))
        self.rate_limit("reset-ip", ip, limit=8, window_seconds=60 * 60)
        self.rate_limit("reset-email", email, limit=4, window_seconds=60 * 60)
        with self.database.connect() as connection:
            user = connection.execute(
                "SELECT * FROM users WHERE email = ? AND status = 'active'",
                (email,),
            ).fetchone()
        if user is not None:
            token = self.issue_token(
                int(user["id"]),
                "reset_password",
                self.config.reset_seconds,
            )
            try:
                self.mailer.send_password_reset(
                    str(user["email"]),
                    str(user["display_name"]),
                    token,
                )
                self.audit("password_reset_requested", ip, user_id=int(user["id"]))
            except Exception:
                self.audit("reset_mail_failed", ip, user_id=int(user["id"]))
        return {
            "ok": True,
            "message": "如果账户存在，你会收到一封密码重置邮件。",
        }

    def resend_verification(self, payload: dict[str, Any], *, ip: str) -> dict[str, Any]:
        if not self.mailer.available:
            raise AuthError(
                503,
                "email_service_unavailable",
                "邮件服务尚未配置，暂时无法发送验证邮件。",
            )
        email = self.normalize_email(payload.get("email"))
        self.rate_limit("verify-ip", ip, limit=8, window_seconds=60 * 60)
        self.rate_limit("verify-email", email, limit=4, window_seconds=60 * 60)
        with self.database.connect() as connection:
            user = connection.execute(
                "SELECT * FROM users WHERE email = ? AND status = 'pending'",
                (email,),
            ).fetchone()
        if user is not None:
            token = self.issue_token(
                int(user["id"]),
                "verify_email",
                self.config.verification_seconds,
            )
            try:
                self.mailer.send_verification(
                    str(user["email"]),
                    str(user["display_name"]),
                    token,
                )
                self.audit("verification_resent", ip, user_id=int(user["id"]))
            except Exception:
                self.audit("verification_mail_failed", ip, user_id=int(user["id"]))
        return {
            "ok": True,
            "message": "如果账户仍待验证，你会收到一封新的验证邮件。",
        }

    def reset_password(
        self,
        payload: dict[str, Any],
        *,
        ip: str,
        user_agent: str,
    ) -> tuple[dict[str, Any], str]:
        raw_token = payload.get("token")
        if not isinstance(raw_token, str) or not 20 <= len(raw_token) <= 256:
            raise AuthError(400, "invalid_token", "重置链接无效或已过期。")
        token_hash = self.keyed_hash("auth-token", raw_token)
        now = utc_now()
        with self.database.connect() as connection:
            token = connection.execute(
                "SELECT auth_tokens.id AS token_id, users.* FROM auth_tokens "
                "JOIN users ON users.id = auth_tokens.user_id "
                "WHERE auth_tokens.purpose = 'reset_password' AND auth_tokens.token_hash = ? "
                "AND auth_tokens.consumed_at IS NULL AND auth_tokens.expires_at > ? "
                "AND users.status = 'active'",
                (token_hash, now),
            ).fetchone()
        if token is None:
            raise AuthError(400, "invalid_token", "重置链接无效或已过期。")

        password = self.passwords.validate(
            payload.get("password"),
            email=str(token["email"]),
        )
        password_hash = self.passwords.hash(password)
        with self.database.connect() as connection:
            connection.execute(
                "UPDATE auth_tokens SET consumed_at = ? WHERE id = ?",
                (now, token["token_id"]),
            )
            connection.execute(
                "UPDATE users SET password_hash = ?, password_changed_at = ?, updated_at = ? WHERE id = ?",
                (password_hash, now, now, token["id"]),
            )
            connection.execute("DELETE FROM sessions WHERE user_id = ?", (token["id"],))
        session_token = self.create_session(
            int(token["id"]),
            ip=ip,
            user_agent=user_agent,
            remember=False,
        )
        self.audit("password_reset_completed", ip, user_id=int(token["id"]))
        return {"ok": True, "message": "密码已经更新，并已重新登录。"}, session_token

    def _safe_next_path(self, raw_next: Any) -> str:
        if (
            isinstance(raw_next, str)
            and 1 <= len(raw_next) <= 512
            and raw_next.startswith("/")
            and not raw_next.startswith("//")
            and "\\" not in raw_next
            and "\r" not in raw_next
            and "\n" not in raw_next
        ):
            return raw_next
        return "/account/"

    def start_oauth(
        self,
        provider: str,
        raw_next: Any,
        *,
        ip: str,
        link_user_id: int | None = None,
    ) -> str:
        if provider not in {"google", "github"} or not self.oauth_client.enabled(provider):
            raise AuthError(404, "oauth_not_configured", "该登录方式尚未配置。")
        self.rate_limit("oauth-start-ip", ip, limit=30, window_seconds=15 * 60)
        now = utc_now()
        state = secrets.token_urlsafe(TOKEN_BYTES)
        verifier = secrets.token_urlsafe(48)
        challenge = base64.urlsafe_b64encode(
            hashlib.sha256(verifier.encode("ascii")).digest()
        ).rstrip(b"=").decode("ascii")
        next_path = self._safe_next_path(raw_next)
        with self.database.connect() as connection:
            connection.execute("DELETE FROM oauth_flows WHERE expires_at <= ?", (now,))
            connection.execute(
                "INSERT INTO oauth_flows(provider, state_hash, code_verifier, next_path, created_at, expires_at, link_user_id) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    provider,
                    self.keyed_hash("oauth-state", state),
                    verifier,
                    next_path,
                    now,
                    now + self.config.oauth_flow_seconds,
                    link_user_id,
                ),
            )
        self.audit("oauth_started", ip, detail=provider)
        try:
            return self.oauth_client.authorization_url(
                provider,
                state=state,
                challenge=challenge,
            )
        except OAuthProviderError as error:
            raise AuthError(502, "oauth_provider_unavailable", "登录平台暂时不可用。") from error

    def consume_oauth_flow(self, provider: str, raw_state: Any) -> tuple[str, str, int | None]:
        if (
            provider not in {"google", "github"}
            or not isinstance(raw_state, str)
            or not 20 <= len(raw_state) <= 256
        ):
            raise AuthError(400, "invalid_oauth_state", "登录请求无效或已过期。")
        state_hash = self.keyed_hash("oauth-state", raw_state)
        now = utc_now()
        with self.database.connect() as connection:
            flow = connection.execute(
                "SELECT id, code_verifier, next_path, link_user_id FROM oauth_flows "
                "WHERE provider = ? AND state_hash = ? AND expires_at > ?",
                (provider, state_hash, now),
            ).fetchone()
            if flow is None:
                raise AuthError(400, "invalid_oauth_state", "登录请求无效或已过期。")
            connection.execute("DELETE FROM oauth_flows WHERE id = ?", (flow["id"],))
        link_user_id = int(flow["link_user_id"]) if flow["link_user_id"] is not None else None
        return str(flow["code_verifier"]), str(flow["next_path"]), link_user_id

    def cancel_oauth(self, provider: str, raw_state: Any, *, ip: str) -> str:
        _, next_path, _ = self.consume_oauth_flow(provider, raw_state)
        self.audit("oauth_cancelled", ip, detail=provider)
        return next_path

    def complete_oauth(
        self,
        provider: str,
        raw_state: Any,
        raw_code: Any,
        *,
        ip: str,
        user_agent: str,
    ) -> tuple[dict[str, Any], str, str]:
        if not isinstance(raw_code, str) or not 4 <= len(raw_code) <= 2048:
            raise AuthError(400, "invalid_oauth_code", "登录授权码无效。")
        verifier, next_path, link_user_id = self.consume_oauth_flow(provider, raw_state)
        try:
            identity = self.oauth_client.exchange_identity(
                provider,
                code=raw_code,
                verifier=verifier,
            )
        except OAuthProviderError as error:
            self.audit("oauth_provider_failed", ip, detail=provider)
            raise AuthError(
                502,
                "oauth_provider_unavailable",
                "没有从登录平台取得可信身份，请重新尝试。",
            ) from error
        payload, session_token = self.login_with_oauth(
            identity,
            ip=ip,
            user_agent=user_agent,
            link_user_id=link_user_id,
        )
        return payload, session_token, next_path

    def _oauth_display_name(self, identity: OAuthIdentity) -> str:
        raw_name = " ".join(str(identity.display_name).strip().split())
        safe_name = "".join(
            character
            for character in raw_name
            if not unicodedata.category(character).startswith("C")
        )[:DISPLAY_NAME_MAX_LENGTH]
        if len(safe_name) >= 2:
            return safe_name
        return "Google member" if identity.provider == "google" else "GitHub member"

    def login_with_oauth(
        self,
        identity: OAuthIdentity,
        *,
        ip: str,
        user_agent: str,
        link_user_id: int | None = None,
    ) -> tuple[dict[str, Any], str]:
        if identity.provider not in {"google", "github"} or not identity.email_verified:
            raise AuthError(400, "oauth_unverified_email", "登录平台没有提供已验证邮箱。")
        if not 1 <= len(identity.subject) <= 255:
            raise AuthError(400, "invalid_oauth_identity", "登录平台身份无效。")
        email = self.normalize_email(identity.email)
        display_name = self._oauth_display_name(identity)
        avatar_url = self.normalize_avatar_url(identity.avatar_url)
        now = utc_now()
        created = False
        linked = False
        with self.database.connect() as connection:
            oauth_row = connection.execute(
                "SELECT users.* FROM oauth_identities "
                "JOIN users ON users.id = oauth_identities.user_id "
                "WHERE oauth_identities.provider = ? AND oauth_identities.provider_subject = ?",
                (identity.provider, identity.subject),
            ).fetchone()
            if link_user_id is not None:
                user = connection.execute(
                    "SELECT * FROM users WHERE id = ? AND status = 'active'",
                    (link_user_id,),
                ).fetchone()
                if user is None:
                    raise AuthError(401, "authentication_required", "绑定登录方式前请重新登录。")
                if oauth_row is not None and int(oauth_row["id"]) != link_user_id:
                    raise AuthError(409, "oauth_identity_in_use", "这个登录身份已绑定到其他账户。")
                existing_provider = connection.execute(
                    "SELECT provider_subject FROM oauth_identities WHERE user_id = ? AND provider = ?",
                    (link_user_id, identity.provider),
                ).fetchone()
                if existing_provider is not None and str(existing_provider["provider_subject"]) != identity.subject:
                    raise AuthError(409, "oauth_account_conflict", "此账户已经绑定了另一个同类登录身份。")
                if existing_provider is None:
                    connection.execute(
                        "INSERT INTO oauth_identities(user_id, provider, provider_subject, provider_email, created_at, last_login_at) "
                        "VALUES (?, ?, ?, ?, ?, ?)",
                        (link_user_id, identity.provider, identity.subject, email, now, now),
                    )
                    linked = True
            elif oauth_row is not None:
                user = oauth_row
            else:
                user = connection.execute(
                    "SELECT * FROM users WHERE email = ?",
                    (email,),
                ).fetchone()
                if user is None:
                    public_id = str(uuid.uuid4())
                    unusable_password = self.passwords.hash(secrets.token_urlsafe(48))
                    cursor = connection.execute(
                        "INSERT INTO users(public_id, email, display_name, avatar_url, password_hash, status, role, "
                        "email_verified_at, created_at, updated_at, password_changed_at, last_login_at) "
                        "VALUES (?, ?, ?, ?, ?, 'active', 'member', ?, ?, ?, ?, ?)",
                        (
                            public_id,
                            email,
                            display_name,
                            avatar_url,
                            unusable_password,
                            now,
                            now,
                            now,
                            now,
                            now,
                        ),
                    )
                    user_id = int(cursor.lastrowid)
                    user = connection.execute(
                        "SELECT * FROM users WHERE id = ?",
                        (user_id,),
                    ).fetchone()
                    created = True
                if user is None:
                    raise AuthError(503, "service_unavailable", "账户服务暂时不可用。")
                if user["status"] == "disabled":
                    raise AuthError(403, "account_disabled", "账户不可用，请联系站点维护者。")
                existing_provider = connection.execute(
                    "SELECT provider_subject FROM oauth_identities WHERE user_id = ? AND provider = ?",
                    (user["id"], identity.provider),
                ).fetchone()
                if existing_provider is not None:
                    raise AuthError(
                        409,
                        "oauth_account_conflict",
                        "该账户已经关联了另一个同类登录身份。",
                    )
                connection.execute(
                    "INSERT INTO oauth_identities(user_id, provider, provider_subject, provider_email, created_at, last_login_at) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (user["id"], identity.provider, identity.subject, email, now, now),
                )
                linked = not created

            if user["status"] == "disabled":
                raise AuthError(403, "account_disabled", "账户不可用，请联系站点维护者。")
            connection.execute(
                "UPDATE oauth_identities SET provider_email = ?, last_login_at = ? "
                "WHERE provider = ? AND provider_subject = ?",
                (email, now, identity.provider, identity.subject),
            )
            connection.execute(
                "UPDATE users SET status = 'active', email_verified_at = COALESCE(email_verified_at, ?), "
                "avatar_url = CASE WHEN ? != '' THEN ? ELSE avatar_url END, "
                "last_login_at = ?, updated_at = ? WHERE id = ?",
                (now, avatar_url, avatar_url, now, now, user["id"]),
            )
            user_id = int(user["id"])

        session_token = self.create_session(
            user_id,
            ip=ip,
            user_agent=user_agent,
            remember=True,
        )
        event = "oauth_account_created" if created else "oauth_identity_linked" if linked else "oauth_login"
        self.audit(event, ip, user_id=user_id, detail=identity.provider)
        with self.database.connect() as connection:
            current_user = connection.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if current_user is None:
            raise AuthError(503, "service_unavailable", "账户服务暂时不可用。")
        return {
            "authenticated": True,
            "provider": identity.provider,
            "user": self.user_payload(current_user),
        }, session_token

    def create_session(
        self,
        user_id: int,
        *,
        ip: str,
        user_agent: str,
        remember: bool,
    ) -> str:
        raw_token = secrets.token_urlsafe(TOKEN_BYTES)
        session_public_id = str(uuid.uuid4())
        now = utc_now()
        lifetime = self.config.remember_seconds if remember else self.config.session_seconds
        device_label, browser_name, os_name = self._device_details(user_agent)
        with self.database.connect() as connection:
            connection.execute("DELETE FROM sessions WHERE expires_at <= ?", (now,))
            connection.execute(
                "INSERT INTO sessions(user_id, token_hash, created_at, last_seen_at, expires_at, remember, ip_hash, user_agent_hash, "
                "public_id, device_label, browser_name, os_name, ip_prefix) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    user_id,
                    self.keyed_hash("session", raw_token),
                    now,
                    now,
                    now + lifetime,
                    1 if remember else 0,
                    self.keyed_hash("ip", ip),
                    self.keyed_hash("ua", user_agent[:512]),
                    session_public_id,
                    device_label,
                    browser_name,
                    os_name,
                    self._masked_ip(ip),
                ),
            )
        return raw_token

    def get_session(self, raw_token: str | None) -> sqlite3.Row | None:
        if not raw_token or len(raw_token) > 256:
            return None
        now = utc_now()
        token_hash = self.keyed_hash("session", raw_token)
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT sessions.id AS session_id, sessions.public_id AS session_public_id, "
                "sessions.last_seen_at, sessions.expires_at, sessions.remember, sessions.device_label, users.* "
                "FROM sessions JOIN users ON users.id = sessions.user_id "
                "WHERE sessions.token_hash = ? AND sessions.expires_at > ? AND users.status = 'active'",
                (token_hash, now),
            ).fetchone()
            if row is not None and now - int(row["last_seen_at"]) >= 300:
                connection.execute(
                    "UPDATE sessions SET last_seen_at = ? WHERE id = ?",
                    (now, row["session_id"]),
                )
        return row

    def require_session(self, raw_token: str | None) -> sqlite3.Row:
        session = self.get_session(raw_token)
        if session is None:
            raise AuthError(401, "authentication_required", "请先登录。")
        return session

    def require_owner(self, raw_token: str | None) -> sqlite3.Row:
        session = self.require_session(raw_token)
        if str(session["role"]) != "owner":
            raise AuthError(403, "owner_required", "只有站点所有者可以执行此操作。")
        return session

    def destroy_session(self, raw_token: str | None, *, ip: str) -> None:
        if not raw_token:
            return
        token_hash = self.keyed_hash("session", raw_token)
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT user_id FROM sessions WHERE token_hash = ?",
                (token_hash,),
            ).fetchone()
            connection.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))
        self.audit("logout", ip, user_id=int(row["user_id"]) if row else None)

    def revoke_other_sessions(self, raw_token: str | None, *, ip: str) -> dict[str, Any]:
        session = self.require_session(raw_token)
        with self.database.connect() as connection:
            connection.execute(
                "DELETE FROM sessions WHERE user_id = ? AND id != ?",
                (session["id"], session["session_id"]),
            )
        self.audit("sessions_revoked", ip, user_id=int(session["id"]))
        return {"ok": True, "message": "其他设备的会话已经退出。"}

    def list_sessions(self, raw_token: str | None) -> dict[str, Any]:
        current = self.require_session(raw_token)
        now = utc_now()
        with self.database.connect() as connection:
            connection.execute("DELETE FROM sessions WHERE expires_at <= ?", (now,))
            rows = connection.execute(
                "SELECT public_id, created_at, last_seen_at, expires_at, remember, device_label, "
                "browser_name, os_name, ip_prefix, id FROM sessions WHERE user_id = ? "
                "ORDER BY last_seen_at DESC",
                (current["id"],),
            ).fetchall()
        return {
            "sessions": [
                {
                    "id": str(row["public_id"]),
                    "created_at": int(row["created_at"]),
                    "last_seen_at": int(row["last_seen_at"]),
                    "expires_at": int(row["expires_at"]),
                    "remember": bool(row["remember"]),
                    "device_label": str(row["device_label"]),
                    "browser": str(row["browser_name"]),
                    "system": str(row["os_name"]),
                    "network": str(row["ip_prefix"]),
                    "current": int(row["id"]) == int(current["session_id"]),
                }
                for row in rows
            ]
        }

    def revoke_session(self, raw_token: str | None, public_id: str, *, ip: str) -> dict[str, Any]:
        current = self.require_session(raw_token)
        try:
            normalized_id = str(uuid.UUID(public_id))
        except (ValueError, AttributeError) as error:
            raise AuthError(404, "session_not_found", "没有找到这个设备会话。") from error
        with self.database.connect() as connection:
            target = connection.execute(
                "SELECT id FROM sessions WHERE public_id = ? AND user_id = ?",
                (normalized_id, current["id"]),
            ).fetchone()
            if target is None:
                raise AuthError(404, "session_not_found", "没有找到这个设备会话。")
            if int(target["id"]) == int(current["session_id"]):
                raise AuthError(400, "cannot_revoke_current_session", "请使用退出登录结束当前设备会话。")
            connection.execute("DELETE FROM sessions WHERE id = ?", (target["id"],))
        self.audit("session_revoked", ip, user_id=int(current["id"]), detail=normalized_id)
        return {"ok": True, "message": "该设备已经退出登录。"}

    def update_profile(
        self,
        raw_token: str | None,
        payload: dict[str, Any],
        *,
        ip: str,
    ) -> dict[str, Any]:
        session = self.require_session(raw_token)
        display_name = self.normalize_display_name(payload.get("display_name"))
        bio = self.normalize_optional_text(payload.get("bio"), maximum=BIO_MAX_LENGTH, field="bio")
        location = self.normalize_optional_text(
            payload.get("location"), maximum=LOCATION_MAX_LENGTH, field="location"
        )
        website_url = self.normalize_website_url(payload.get("website_url"))
        now = utc_now()
        with self.database.connect() as connection:
            connection.execute(
                "UPDATE users SET display_name = ?, bio = ?, location = ?, website_url = ?, updated_at = ? WHERE id = ?",
                (display_name, bio, location, website_url, now, session["id"]),
            )
        self.audit("profile_updated", ip, user_id=int(session["id"]))
        return {
            "ok": True,
            "display_name": display_name,
            "bio": bio,
            "location": location,
            "website_url": website_url,
            "message": "个人资料已更新。",
        }

    @staticmethod
    def _decimal_text(value: Decimal, places: int = 2) -> str:
        quantized = value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
        return format(quantized, f".{places}f")

    def _investment_decimal(
        self,
        raw_value: Any,
        *,
        field: str,
        places: int,
        positive: bool = False,
    ) -> Decimal:
        try:
            normalized_raw = "0" if raw_value is None or raw_value == "" else raw_value
            value = Decimal(str(normalized_raw).strip())
        except (InvalidOperation, ValueError):
            raise AuthError(400, f"invalid_{field}", "请输入有效数字。") from None
        if not value.is_finite() or value < 0 or (positive and value <= 0):
            raise AuthError(400, f"invalid_{field}", "数值必须大于零。" if positive else "数值不能小于零。")
        if value.as_tuple().exponent < -places:
            raise AuthError(400, f"invalid_{field}", f"该数值最多保留 {places} 位小数。")
        if value > Decimal("999999999999"):
            raise AuthError(400, f"invalid_{field}", "数值超出可保存范围。")
        return value

    @staticmethod
    def _investment_fee(quantity: Decimal, gross: Decimal) -> tuple[Decimal, Decimal, Decimal]:
        sec_fee = (gross * SEC_FEE_RATE).quantize(Decimal("0.01"), rounding=ROUND_UP)
        taf_raw = quantity * FINRA_TAF_PER_SHARE
        taf_fee = min(FINRA_TAF_MAX, max(FINRA_TAF_MIN, taf_raw)).quantize(
            Decimal("0.01"), rounding=ROUND_UP
        )
        return sec_fee + taf_fee, sec_fee, taf_fee

    def normalize_investment_transaction(
        self,
        payload: dict[str, Any],
        *,
        connection: sqlite3.Connection,
    ) -> dict[str, Any]:
        transaction_type = str(payload.get("transaction_type") or "").strip().lower()
        if transaction_type not in INVESTMENT_TRANSACTION_TYPES:
            raise AuthError(400, "invalid_transaction_type", "请选择有效的流水类型。")

        raw_account_id = payload.get("account_id")
        try:
            account_public_id = str(uuid.UUID(str(raw_account_id)))
        except (ValueError, TypeError, AttributeError) as error:
            raise AuthError(400, "invalid_investment_account", "请选择一个投资账户。") from error
        account = connection.execute(
            "SELECT id, public_id, name FROM investment_accounts WHERE public_id = ?",
            (account_public_id,),
        ).fetchone()
        if account is None:
            raise AuthError(404, "investment_account_not_found", "没有找到这个投资账户。")

        trade_date = str(payload.get("trade_date") or "").strip()
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", trade_date):
            raise AuthError(400, "invalid_trade_date", "请输入有效的成交日期。")
        try:
            time.strptime(trade_date, "%Y-%m-%d")
        except ValueError as error:
            raise AuthError(400, "invalid_trade_date", "请输入有效的成交日期。") from error
        trade_time = str(
            payload.get("trade_time")
            or datetime.now(timezone(timedelta(hours=8))).strftime("%H:%M")
        ).strip()
        if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", trade_time):
            raise AuthError(400, "invalid_trade_time", "请输入有效的成交时间。")

        raw_symbol = str(payload.get("symbol") or "").strip().upper()
        symbol = raw_symbol.replace(" ", "")
        needs_symbol = transaction_type in {"buy", "sell", "dividend"}
        if needs_symbol and not re.fullmatch(r"[A-Z0-9][A-Z0-9.\-]{0,11}", symbol):
            raise AuthError(400, "invalid_symbol", "请输入有效的美股代码。")
        if not needs_symbol:
            symbol = ""

        quantity = Decimal("0")
        unit_price = Decimal("0")
        amount = Decimal("0")
        fee = Decimal("0")
        tax = Decimal("0")
        fee_mode = "auto"

        if transaction_type in {"buy", "sell"}:
            quantity = self._investment_decimal(
                payload.get("quantity"), field="quantity", places=INVESTMENT_QUANTITY_PLACES, positive=True
            )
            unit_price = self._investment_decimal(
                payload.get("unit_price"), field="unit_price", places=INVESTMENT_PRICE_PLACES, positive=True
            )
            amount = (quantity * unit_price).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            requested_fee_mode = str(payload.get("fee_mode") or "auto").strip().lower()
            fee_mode = "manual" if requested_fee_mode == "manual" else "auto"
            if fee_mode == "manual":
                fee = self._investment_decimal(payload.get("fee"), field="fee", places=2)
            elif transaction_type == "sell":
                fee, _, _ = self._investment_fee(quantity, amount)
            tax = self._investment_decimal(payload.get("tax"), field="tax", places=2)
        elif transaction_type == "dividend":
            amount = self._investment_decimal(
                payload.get("amount"), field="amount", places=INVESTMENT_DIVIDEND_PLACES, positive=True
            )
            fee_mode = "manual"
            fee = self._investment_decimal(payload.get("fee"), field="fee", places=2)
            raw_tax = payload.get("tax")
            if raw_tax is None or raw_tax == "":
                tax = (amount * Decimal("0.10")).quantize(
                    Decimal(1).scaleb(-INVESTMENT_DIVIDEND_PLACES), rounding=ROUND_HALF_UP
                )
            else:
                tax = self._investment_decimal(
                    raw_tax, field="tax", places=INVESTMENT_DIVIDEND_PLACES
                )
            if fee + tax > amount:
                raise AuthError(400, "invalid_dividend_deductions", "股息税费不能高于税前股息。")
        else:
            amount = self._investment_decimal(
                payload.get("amount"), field="amount", places=INVESTMENT_AMOUNT_PLACES, positive=True
            )

        return {
            "account_db_id": int(account["id"]),
            "account_id": str(account["public_id"]),
            "transaction_type": transaction_type,
            "trade_date": trade_date,
            "trade_time": trade_time,
            "symbol": symbol,
            "quantity": self._decimal_text(quantity, INVESTMENT_QUANTITY_PLACES),
            "unit_price": self._decimal_text(unit_price, INVESTMENT_PRICE_PLACES),
            "amount": self._decimal_text(
                amount,
                INVESTMENT_DIVIDEND_PLACES
                if transaction_type == "dividend"
                else INVESTMENT_AMOUNT_PLACES,
            ),
            "fee": self._decimal_text(fee),
            "tax": self._decimal_text(
                tax,
                INVESTMENT_DIVIDEND_PLACES
                if transaction_type == "dividend"
                else INVESTMENT_AMOUNT_PLACES,
            ),
            "fee_mode": fee_mode,
            "note": self.normalize_optional_text(
                payload.get("note"), maximum=INVESTMENT_NOTE_MAX_LENGTH, field="investment_note"
            ),
        }

    @staticmethod
    def _investment_transaction_payload(row: sqlite3.Row) -> dict[str, Any]:
        transaction_type = str(row["transaction_type"])
        money_places = (
            INVESTMENT_DIVIDEND_PLACES
            if transaction_type == "dividend"
            else INVESTMENT_AMOUNT_PLACES
        )
        quantity = Decimal(str(row["quantity"]))
        amount = Decimal(str(row["amount"]))
        fee = Decimal(str(row["fee"]))
        fee_breakdown: dict[str, str] = {}
        if row["transaction_type"] == "sell" and row["fee_mode"] == "auto":
            _, sec_fee, taf_fee = AuthService._investment_fee(quantity, amount)
            fee_breakdown = {
                "sec": AuthService._decimal_text(sec_fee),
                "finra_taf": AuthService._decimal_text(taf_fee),
            }
        return {
            "id": str(row["public_id"]),
            "account_id": str(row["account_public_id"]),
            "account_name": str(row["account_name"]),
            "transaction_type": transaction_type,
            "trade_date": str(row["trade_date"]),
            "trade_time": str(row["trade_time"]),
            "symbol": str(row["symbol"]),
            "quantity": AuthService._decimal_text(quantity, INVESTMENT_QUANTITY_PLACES),
            "unit_price": AuthService._decimal_text(Decimal(str(row["unit_price"])), INVESTMENT_PRICE_PLACES),
            "amount": AuthService._decimal_text(amount, money_places),
            "fee": AuthService._decimal_text(fee),
            "tax": AuthService._decimal_text(Decimal(str(row["tax"])), money_places),
            "fee_mode": str(row["fee_mode"]),
            "fee_breakdown": fee_breakdown,
            "note": str(row["note"]),
            "created_at": int(row["created_at"]),
            "updated_at": int(row["updated_at"]),
        }

    @staticmethod
    def _investment_rows(connection: sqlite3.Connection) -> list[sqlite3.Row]:
        return connection.execute(
            "SELECT investment_transactions.*, investment_accounts.public_id AS account_public_id, "
            "investment_accounts.name AS account_name FROM investment_transactions "
            "JOIN investment_accounts ON investment_accounts.id = investment_transactions.account_id "
            "ORDER BY trade_date ASC, trade_time ASC, investment_transactions.id ASC"
        ).fetchall()

    @staticmethod
    def _investment_accounts(connection: sqlite3.Connection) -> list[sqlite3.Row]:
        return connection.execute(
            "SELECT * FROM investment_accounts ORDER BY display_order ASC, id ASC"
        ).fetchall()

    def _calculate_investment_state(
        self,
        accounts: list[sqlite3.Row],
        rows: list[sqlite3.Row],
        *,
        reject_oversell: bool = True,
    ) -> dict[str, dict[str, Any]]:
        state: dict[str, dict[str, Any]] = {}
        for account in accounts:
            account_id = str(account["public_id"])
            state[account_id] = {
                "id": account_id,
                "name": str(account["name"]),
                "display_order": int(account["display_order"]),
                "cash": Decimal("0"),
                "deposits": Decimal("0"),
                "withdrawals": Decimal("0"),
                "expenses": Decimal("0"),
                "positions": {},
            }

        for row in rows:
            account_id = str(row["account_public_id"])
            account = state[account_id]
            transaction_type = str(row["transaction_type"])
            symbol = str(row["symbol"])
            amount = Decimal(str(row["amount"]))
            fee = Decimal(str(row["fee"]))
            tax = Decimal(str(row["tax"]))
            quantity = Decimal(str(row["quantity"]))

            if transaction_type == "deposit":
                account["cash"] += amount
                account["deposits"] += amount
                continue
            if transaction_type == "withdrawal":
                account["cash"] -= amount
                account["withdrawals"] += amount
                continue
            if transaction_type in {"fee", "tax"}:
                account["cash"] -= amount
                account["expenses"] += amount
                continue
            if transaction_type == "dividend":
                account["cash"] += amount - fee - tax
                position = account["positions"].setdefault(
                    symbol, {"lots": [], "realized": Decimal("0"), "dividends": Decimal("0")}
                )
                position["dividends"] += amount - fee - tax
                continue

            position = account["positions"].setdefault(
                symbol, {"lots": [], "realized": Decimal("0"), "dividends": Decimal("0")}
            )
            if transaction_type == "buy":
                total_cost = amount + fee + tax
                position["lots"].append({"quantity": quantity, "cost": total_cost})
                account["cash"] -= total_cost
                continue

            remaining = quantity
            consumed_cost = Decimal("0")
            for lot in position["lots"]:
                if remaining <= 0:
                    break
                lot_quantity = lot["quantity"]
                if lot_quantity <= 0:
                    continue
                used = min(remaining, lot_quantity)
                cost_used = lot["cost"] * used / lot_quantity
                lot["quantity"] -= used
                lot["cost"] -= cost_used
                consumed_cost += cost_used
                remaining -= used
            if remaining > Decimal("0.0000001"):
                if reject_oversell:
                    raise AuthError(
                        409,
                        "insufficient_position",
                        f"{account['name']} 的 {symbol} 持仓不足，无法保存这笔卖出。",
                    )
            net_proceeds = amount - fee - tax
            position["realized"] += net_proceeds - consumed_cost
            account["cash"] += net_proceeds
        return state

    def _fetch_longbridge_overnight(self, symbol: str, previous: Decimal) -> dict[str, Any] | None:
        if not self.config.longbridge_overnight_enabled:
            return None
        environment = os.environ.copy()
        environment["HOME"] = self.config.longbridge_home
        environment["LONGBRIDGE_ENABLE_OVERNIGHT"] = "true"
        completed = subprocess.run(
            [
                self.config.longbridge_cli_path,
                "quote",
                f"{symbol}.US",
                "--format",
                "json",
            ],
            capture_output=True,
            check=True,
            env=environment,
            text=True,
            timeout=self.config.quote_timeout_seconds,
        )
        payload = json.loads(completed.stdout)
        candidates = payload if isinstance(payload, list) else [payload]
        if isinstance(payload, dict):
            for key in ("data", "quotes", "result"):
                value = payload.get(key)
                if isinstance(value, list):
                    candidates = value
                    break
                if isinstance(value, dict):
                    candidates = [value]
                    break
        quote = next((item for item in candidates if isinstance(item, dict)), None)
        if quote is None:
            return None
        overnight = quote.get("over_night_quote") or quote.get("overnight_quote")
        if not isinstance(overnight, dict):
            return None
        price = Decimal(
            str(
                overnight.get("last_done")
                or overnight.get("last")
                or overnight.get("price")
                or "0"
            )
        )
        if price <= 0:
            return None
        reference = Decimal(
            str(overnight.get("prev_close") or quote.get("prev_close") or previous)
        )
        change = price - reference
        change_percent = change / reference * 100 if reference else Decimal("0")
        raw_time = overnight.get("timestamp") or overnight.get("time") or 0
        try:
            market_time = int(raw_time)
        except (TypeError, ValueError):
            market_time = int(datetime.fromisoformat(str(raw_time).replace("Z", "+00:00")).timestamp())
        return {
            "price": self._decimal_text(price, INVESTMENT_PRICE_PLACES),
            "change": self._decimal_text(change),
            "change_percent": self._decimal_text(change_percent),
            "market_time": market_time,
        }

    def _fetch_investment_quote(self, symbol: str) -> dict[str, Any]:
        safe_symbol = symbol.replace("^", "%5E")
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{safe_symbol}?interval=1d&range=1y"
        request = Request(url, headers={"User-Agent": "DuskRainInvestment/1.0"})
        with urlopen(request, timeout=self.config.quote_timeout_seconds) as response:
            payload = json.loads(response.read(512 * 1024).decode("utf-8"))
        result = ((payload.get("chart") or {}).get("result") or [None])[0]
        if not isinstance(result, dict):
            raise ValueError("quote result is unavailable")
        meta = result.get("meta") or {}
        currency = str(meta.get("currency") or "").upper()
        if currency and currency != "USD":
            raise ValueError("quote is not denominated in USD")
        price = Decimal(str(meta.get("regularMarketPrice") or meta.get("previousClose") or "0"))
        previous = Decimal(str(meta.get("previousClose") or meta.get("chartPreviousClose") or price))
        if price <= 0:
            raise ValueError("quote price is unavailable")
        timestamps = result.get("timestamp") or []
        quote_blocks = ((result.get("indicators") or {}).get("quote") or [{}])
        closes = quote_blocks[0].get("close") or []
        history = [
            [int(timestamp), round(float(close), 4)]
            for timestamp, close in zip(timestamps, closes)
            if close is not None
        ][-370:]
        regular_market_time = int(meta.get("regularMarketTime") or 0)
        if regular_market_time:
            history = [
                item
                for item in history
                if datetime.fromtimestamp(int(item[0]), timezone.utc).date()
                != datetime.fromtimestamp(regular_market_time, timezone.utc).date()
            ]
            history.append([regular_market_time, round(float(price), 4)])
            history = history[-370:]
        if len(history) >= 2:
            previous = Decimal(str(history[-2][1]))
        if previous <= 0:
            previous = price
        extended: dict[str, Any] = {}
        try:
            intraday_url = (
                f"https://query1.finance.yahoo.com/v8/finance/chart/{safe_symbol}"
                "?interval=5m&range=1d&includePrePost=true"
            )
            intraday_request = Request(
                intraday_url, headers={"User-Agent": "DuskRainInvestment/1.0"}
            )
            with urlopen(
                intraday_request, timeout=self.config.quote_timeout_seconds
            ) as response:
                intraday_payload = json.loads(response.read(1024 * 1024).decode("utf-8"))
            intraday_result = ((intraday_payload.get("chart") or {}).get("result") or [None])[0]
            if isinstance(intraday_result, dict):
                intraday_meta = intraday_result.get("meta") or {}
                periods = intraday_meta.get("currentTradingPeriod") or {}
                intraday_timestamps = intraday_result.get("timestamp") or []
                intraday_blocks = ((intraday_result.get("indicators") or {}).get("quote") or [{}])
                intraday_closes = intraday_blocks[0].get("close") or []
                for period_name in ("pre", "post"):
                    period = periods.get(period_name) or {}
                    start = int(period.get("start") or 0)
                    end = int(period.get("end") or 0)
                    points = [
                        (int(timestamp), Decimal(str(close)))
                        for timestamp, close in zip(intraday_timestamps, intraday_closes)
                        if close is not None and start <= int(timestamp) <= end
                    ]
                    if not points:
                        continue
                    quote_time, quote_price = points[-1]
                    change = quote_price - previous
                    change_percent = change / previous * 100 if previous else Decimal("0")
                    extended[period_name] = {
                        "price": self._decimal_text(quote_price, INVESTMENT_PRICE_PLACES),
                        "change": self._decimal_text(change),
                        "change_percent": self._decimal_text(change_percent),
                        "market_time": quote_time,
                    }
        except Exception:
            extended = {}
        try:
            overnight = self._fetch_longbridge_overnight(symbol, previous)
            if overnight:
                extended["overnight"] = overnight
        except Exception:
            pass
        return {
            "symbol": symbol,
            "price": self._decimal_text(price, INVESTMENT_PRICE_PLACES),
            "previous_close": self._decimal_text(previous, INVESTMENT_PRICE_PLACES),
            "history": history,
            "extended": extended,
            "market_time": int(regular_market_time or (history[-1][0] if history else 0)),
        }

    def _investment_quote(
        self,
        symbol: str,
        *,
        fallback_price: Decimal,
    ) -> dict[str, Any]:
        now = utc_now()
        with self.database.connect() as connection:
            cached = connection.execute(
                "SELECT * FROM investment_quote_cache WHERE symbol = ?", (symbol,)
            ).fetchone()
        if cached is not None and now - int(cached["fetched_at"]) < self.config.quote_cache_seconds:
            return {
                "symbol": symbol,
                "price": str(cached["price"]),
                "previous_close": str(cached["previous_close"]),
                "history": json.loads(str(cached["history_json"])),
                "extended": json.loads(str(cached["extended_json"] or "{}")),
                "market_time": int(cached["market_time"]),
                "stale": False,
            }
        try:
            quote = self._fetch_investment_quote(symbol)
            with self.database.connect() as connection:
                connection.execute(
                    "INSERT INTO investment_quote_cache(symbol, price, previous_close, history_json, extended_json, market_time, fetched_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(symbol) DO UPDATE SET price = excluded.price, "
                    "previous_close = excluded.previous_close, history_json = excluded.history_json, extended_json = excluded.extended_json, "
                    "market_time = excluded.market_time, fetched_at = excluded.fetched_at",
                    (
                        symbol,
                        quote["price"],
                        quote["previous_close"],
                        json.dumps(quote["history"], separators=(",", ":")),
                        json.dumps(quote["extended"], separators=(",", ":")),
                        quote["market_time"],
                        now,
                    ),
                )
            quote["stale"] = False
            return quote
        except Exception:
            if cached is not None:
                return {
                    "symbol": symbol,
                    "price": str(cached["price"]),
                    "previous_close": str(cached["previous_close"]),
                    "history": json.loads(str(cached["history_json"])),
                    "extended": json.loads(str(cached["extended_json"] or "{}")),
                    "market_time": int(cached["market_time"]),
                    "stale": True,
                }
            safe_fallback = fallback_price if fallback_price > 0 else Decimal("0")
            return {
                "symbol": symbol,
                "price": self._decimal_text(safe_fallback, INVESTMENT_PRICE_PLACES),
                "previous_close": self._decimal_text(safe_fallback, INVESTMENT_PRICE_PLACES),
                "history": [],
                "extended": {},
                "market_time": 0,
                "stale": True,
            }

    @staticmethod
    def _investment_market_date(row: sqlite3.Row) -> str:
        trade_date = str(row["trade_date"])
        if str(row["transaction_type"]) not in {"buy", "sell"}:
            return trade_date
        trade_time = str(row["trade_time"] or "12:00")
        local = datetime.strptime(f"{trade_date} {trade_time}", "%Y-%m-%d %H:%M")
        hong_kong = timezone(timedelta(hours=8))
        try:
            eastern = ZoneInfo("America/New_York")
        except ZoneInfoNotFoundError:
            eastern = timezone(timedelta(hours=-4))
        return local.replace(tzinfo=hong_kong).astimezone(eastern).date().isoformat()

    def _investment_daily_pnl(
        self,
        accounts: list[sqlite3.Row],
        rows: list[sqlite3.Row],
        quotes: dict[str, dict[str, Any]],
    ) -> list[dict[str, str]]:
        closes_by_symbol: dict[str, dict[str, Decimal]] = {}
        for symbol, quote in quotes.items():
            closes: dict[str, Decimal] = {}
            for timestamp, close in quote.get("history") or []:
                trade_date = datetime.fromtimestamp(int(timestamp), timezone.utc).date().isoformat()
                closes[trade_date] = Decimal(str(close))
            if closes:
                closes_by_symbol[symbol] = closes
        dates = sorted({date for closes in closes_by_symbol.values() for date in closes})
        results: list[dict[str, str]] = []
        previous_profit: Decimal | None = None
        for trade_date in dates:
            period_rows = [
                row for row in rows if self._investment_market_date(row) <= trade_date
            ]
            period_state = self._calculate_investment_state(accounts, period_rows)
            total_market = Decimal("0")
            total_profit = Decimal("0")
            complete = True
            for account in period_state.values():
                realized = sum(
                    (position["realized"] for position in account["positions"].values()),
                    Decimal("0"),
                )
                unrealized = Decimal("0")
                for symbol, position in account["positions"].items():
                    quantity = sum(
                        (lot["quantity"] for lot in position["lots"]), Decimal("0")
                    )
                    if quantity <= 0:
                        continue
                    available = [
                        (date, close)
                        for date, close in closes_by_symbol.get(symbol, {}).items()
                        if date <= trade_date
                    ]
                    if not available:
                        complete = False
                        break
                    close = max(available, key=lambda item: item[0])[1]
                    cost = sum((lot["cost"] for lot in position["lots"]), Decimal("0"))
                    market_value = quantity * close
                    total_market += market_value
                    unrealized += market_value - cost
                if not complete:
                    break
                total_profit += realized + unrealized
            if not complete:
                continue
            if previous_profit is not None:
                results.append(
                    {
                        "date": trade_date,
                        "profit": self._decimal_text(total_profit - previous_profit),
                        "cumulative_profit": self._decimal_text(total_profit),
                        "market_value": self._decimal_text(total_market),
                    }
                )
            previous_profit = total_profit
        meaningful = [
            item
            for item in results
            if any(
                Decimal(item[field]) != 0
                for field in ("profit", "cumulative_profit", "market_value")
            )
        ]
        return meaningful[-370:]

    def _public_investment_trades(self, rows: list[sqlite3.Row]) -> list[dict[str, str]]:
        return [
            {
                "id": str(row["public_id"]),
                "account_id": str(row["account_public_id"]),
                "account_name": str(row["account_name"]),
                "type": str(row["transaction_type"]),
                "date": str(row["trade_date"]),
                "time": str(row["trade_time"]),
                "symbol": str(row["symbol"]),
                "quantity": self._decimal_text(
                    Decimal(str(row["quantity"])), INVESTMENT_QUANTITY_PLACES
                ),
                "unit_price": self._decimal_text(
                    Decimal(str(row["unit_price"])), INVESTMENT_PRICE_PLACES
                ),
                "amount": self._decimal_text(Decimal(str(row["amount"]))),
                "fee": self._decimal_text(Decimal(str(row["fee"]))),
                "tax": self._decimal_text(Decimal(str(row["tax"]))),
            }
            for row in reversed(rows)
            if str(row["transaction_type"]) in {"deposit", "withdrawal", "buy", "sell"}
        ][:100]

    @staticmethod
    def _investment_latest_quote(quote: dict[str, Any]) -> tuple[Decimal, str, int]:
        candidates: list[tuple[Decimal, str, int]] = [
            (
                Decimal(str(quote["price"])),
                "regular",
                int(quote.get("market_time") or 0),
            )
        ]
        for session in ("overnight", "pre", "post"):
            value = (quote.get("extended") or {}).get(session)
            if not isinstance(value, dict):
                continue
            session_price = Decimal(str(value.get("price") or "0"))
            session_time = int(value.get("market_time") or 0)
            if session_price > 0 and session_time > 0:
                candidates.append((session_price, session, session_time))
        return max(candidates, key=lambda item: item[2])

    def list_investment_portfolio(self) -> dict[str, Any]:
        with self.database.connect() as connection:
            accounts = self._investment_accounts(connection)
            rows = self._investment_rows(connection)
        state = self._calculate_investment_state(accounts, rows)
        symbols: dict[str, Decimal] = {}
        for row in reversed(rows):
            symbol = str(row["symbol"] or "")
            if (
                symbol
                and str(row["transaction_type"]) in {"buy", "sell"}
                and symbol not in symbols
            ):
                symbols[symbol] = Decimal(str(row["unit_price"] or "0"))
        for account in state.values():
            for symbol, position in account["positions"].items():
                quantity = sum((lot["quantity"] for lot in position["lots"]), Decimal("0"))
                if quantity <= 0:
                    continue
                latest_price = next(
                    (
                        Decimal(str(row["unit_price"]))
                        for row in reversed(rows)
                        if row["symbol"] == symbol and Decimal(str(row["unit_price"])) > 0
                    ),
                    Decimal("0"),
                )
                symbols.setdefault(symbol, latest_price)
        symbol_items = sorted(symbols.items())
        if symbol_items:
            with ThreadPoolExecutor(max_workers=min(6, len(symbol_items))) as executor:
                quote_values = list(
                    executor.map(
                        lambda item: self._investment_quote(item[0], fallback_price=item[1]),
                        symbol_items,
                    )
                )
            quotes = {symbol: quote for (symbol, _), quote in zip(symbol_items, quote_values)}
        else:
            quotes = {}

        daily_by_account: dict[str, list[dict[str, str]]] = {}
        trades_by_account: dict[str, list[dict[str, str]]] = {}
        for account_row in accounts:
            account_public_id = str(account_row["public_id"])
            account_rows = [
                row for row in rows if int(row["account_id"]) == int(account_row["id"])
            ]
            daily_by_account[account_public_id] = self._investment_daily_pnl(
                [account_row], account_rows, quotes
            )
            trades_by_account[account_public_id] = self._public_investment_trades(account_rows)

        public_accounts: list[dict[str, Any]] = []
        overall_market = Decimal("0")
        overall_cost = Decimal("0")
        overall_unrealized = Decimal("0")
        overall_realized = Decimal("0")
        overall_dividends = Decimal("0")
        overall_expenses = Decimal("0")
        overall_investment_profit = Decimal("0")
        overall_day_change = Decimal("0")
        overall_cash = Decimal("0")
        latest_market_time = 0
        stale_quotes = False
        for account in sorted(state.values(), key=lambda item: item["display_order"]):
            holdings: list[dict[str, Any]] = []
            account_market = Decimal("0")
            account_cost = Decimal("0")
            account_day_change = Decimal("0")
            for symbol, position in sorted(account["positions"].items()):
                quantity = sum((lot["quantity"] for lot in position["lots"]), Decimal("0"))
                if quantity <= 0:
                    continue
                total_cost = sum((lot["cost"] for lot in position["lots"]), Decimal("0"))
                average_cost = total_cost / quantity
                quote = quotes[symbol]
                price, quote_session, quote_time = self._investment_latest_quote(quote)
                previous = Decimal(str(quote["previous_close"]))
                market_value = quantity * price
                unrealized = market_value - total_cost
                day_change = quantity * (price - previous)
                unrealized_percent = unrealized / total_cost * 100 if total_cost else Decimal("0")
                day_percent = (price - previous) / previous * 100 if previous else Decimal("0")
                holdings.append(
                    {
                        "symbol": symbol,
                        "quantity": self._decimal_text(quantity, INVESTMENT_QUANTITY_PLACES),
                        "average_cost": self._decimal_text(average_cost, INVESTMENT_PRICE_PLACES),
                        "total_cost": self._decimal_text(total_cost),
                        "current_price": self._decimal_text(price, INVESTMENT_PRICE_PLACES),
                        "quote_session": quote_session,
                        "quote_time": quote_time,
                        "market_value": self._decimal_text(market_value),
                        "unrealized": self._decimal_text(unrealized),
                        "unrealized_percent": self._decimal_text(unrealized_percent),
                        "day_change": self._decimal_text(day_change),
                        "day_change_percent": self._decimal_text(day_percent),
                        "realized": self._decimal_text(position["realized"]),
                        "dividends": self._decimal_text(position["dividends"]),
                        "history": quote["history"][-30:],
                        "extended": quote["extended"],
                        "quote_stale": bool(quote["stale"]),
                    }
                )
                account_market += market_value
                account_cost += total_cost
                account_day_change += day_change
                latest_market_time = max(latest_market_time, quote_time)
                stale_quotes = stale_quotes or bool(quote["stale"])
            account_unrealized = account_market - account_cost
            account_realized = sum(
                (position["realized"] for position in account["positions"].values()), Decimal("0")
            )
            account_dividends = sum(
                (position["dividends"] for position in account["positions"].values()), Decimal("0")
            )
            account_investment_profit = (
                account_realized + account_unrealized + account_dividends - account["expenses"]
            )
            public_accounts.append(
                {
                    "id": account["id"],
                    "name": account["name"],
                    "holdings": holdings,
                    "trades": trades_by_account.get(account["id"], []),
                    "daily_pnl": daily_by_account.get(account["id"], []),
                    "summary": {
                        "market_value": self._decimal_text(account_market),
                        "total_cost": self._decimal_text(account_cost),
                        "unrealized": self._decimal_text(account_unrealized),
                        "unrealized_percent": self._decimal_text(
                            account_unrealized / account_cost * 100 if account_cost else Decimal("0")
                        ),
                        "day_change": self._decimal_text(account_day_change),
                        "realized": self._decimal_text(account_realized),
                        "dividends": self._decimal_text(account_dividends),
                        "expenses": self._decimal_text(account["expenses"]),
                        "investment_profit": self._decimal_text(account_investment_profit),
                        "cash": self._decimal_text(account["cash"]),
                        "total_assets": self._decimal_text(account_market + account["cash"]),
                    },
                }
            )
            overall_market += account_market
            overall_cost += account_cost
            overall_unrealized += account_unrealized
            overall_realized += account_realized
            overall_dividends += account_dividends
            overall_expenses += account["expenses"]
            overall_investment_profit += account_investment_profit
            overall_day_change += account_day_change
            overall_cash += account["cash"]

        return {
            "currency": "USD",
            "cost_basis": "FIFO",
            "accounts": public_accounts,
            "summary": {
                "market_value": self._decimal_text(overall_market),
                "total_cost": self._decimal_text(overall_cost),
                "unrealized": self._decimal_text(overall_unrealized),
                "unrealized_percent": self._decimal_text(
                    overall_unrealized / overall_cost * 100 if overall_cost else Decimal("0")
                ),
                "day_change": self._decimal_text(overall_day_change),
                "realized": self._decimal_text(overall_realized),
                "dividends": self._decimal_text(overall_dividends),
                "expenses": self._decimal_text(overall_expenses),
                "investment_profit": self._decimal_text(overall_investment_profit),
                "cash": self._decimal_text(overall_cash),
                "total_assets": self._decimal_text(overall_market + overall_cash),
            },
            "daily_pnl": self._investment_daily_pnl(accounts, rows, quotes),
            "trades": self._public_investment_trades(rows),
            "quotes": {
                "market_time": latest_market_time,
                "stale": stale_quotes,
                "delay_notice": "行情由第三方数据源提供，可能延迟。",
            },
        }

    def list_investment_admin(self, raw_token: str | None) -> dict[str, Any]:
        self.require_owner(raw_token)
        with self.database.connect() as connection:
            accounts = self._investment_accounts(connection)
            rows = self._investment_rows(connection)
            notification_recipients = [
                str(row["email"])
                for row in connection.execute(
                    "SELECT email FROM investment_notification_recipients ORDER BY created_at, email"
                ).fetchall()
            ]
        state = self._calculate_investment_state(accounts, rows)
        return {
            "accounts": [
                {
                    "id": str(account["public_id"]),
                    "name": str(account["name"]),
                    "display_order": int(account["display_order"]),
                    "cash": self._decimal_text(state[str(account["public_id"])]["cash"]),
                    "deposits": self._decimal_text(state[str(account["public_id"])]["deposits"]),
                    "withdrawals": self._decimal_text(state[str(account["public_id"])]["withdrawals"]),
                    "net_contributions": self._decimal_text(
                        state[str(account["public_id"])]["deposits"]
                        - state[str(account["public_id"])]["withdrawals"]
                    ),
                }
                for account in accounts
            ],
            "transactions": [self._investment_transaction_payload(row) for row in reversed(rows)],
            "fee_schedule": {
                "name": "HSBC Trade25",
                "currency": "USD",
                "brokerage": "0.00",
                "sec_rate": str(SEC_FEE_RATE),
                "finra_per_share": str(FINRA_TAF_PER_SHARE),
                "finra_min": str(FINRA_TAF_MIN),
                "finra_max": str(FINRA_TAF_MAX),
                "effective_from": "2026-04-04",
            },
            "trade_notification": {
                "recipients": notification_recipients,
                "enabled": bool(notification_recipients) and self.mailer.available,
            },
        }

    def update_investment_notification_recipients(
        self, raw_token: str | None, payload: dict[str, Any], *, ip: str
    ) -> dict[str, Any]:
        owner = self.require_owner(raw_token)
        raw_recipients = payload.get("recipients", [])
        if isinstance(raw_recipients, str):
            candidates = re.split(r"[,;\n\r]+", raw_recipients)
        elif isinstance(raw_recipients, list):
            candidates = raw_recipients
        else:
            raise AuthError(400, "invalid_notification_recipients", "请输入有效的收件邮箱。")
        recipients: list[str] = []
        for candidate in candidates:
            if isinstance(candidate, str) and not candidate.strip():
                continue
            email = self.normalize_email(candidate)
            if email not in recipients:
                recipients.append(email)
        if len(recipients) > 10:
            raise AuthError(400, "too_many_notification_recipients", "最多可添加 10 个收件邮箱。")
        now = utc_now()
        with self.database.connect() as connection:
            connection.execute("DELETE FROM investment_notification_recipients")
            connection.executemany(
                "INSERT INTO investment_notification_recipients(email, created_at) VALUES (?, ?)",
                [(email, now) for email in recipients],
            )
        self.audit(
            "investment_notification_recipients_updated",
            ip,
            user_id=int(owner["id"]),
            detail=f"count={len(recipients)}",
        )
        return {
            "ok": True,
            "trade_notification": {
                "recipients": recipients,
                "enabled": bool(recipients) and self.mailer.available,
            },
        }

    def create_investment_transaction(
        self, raw_token: str | None, payload: dict[str, Any], *, ip: str
    ) -> dict[str, Any]:
        owner = self.require_owner(raw_token)
        if "send_email" in payload and not isinstance(payload.get("send_email"), bool):
            raise AuthError(400, "invalid_notification_choice", "邮件发送选项无效。")
        send_email = payload.get("send_email") is True
        public_id = str(uuid.uuid4())
        now = utc_now()
        with self.database.connect() as connection:
            values = self.normalize_investment_transaction(payload, connection=connection)
            configured_recipients = [
                str(item["email"])
                for item in connection.execute(
                    "SELECT email FROM investment_notification_recipients ORDER BY created_at, email"
                ).fetchall()
            ]
            raw_selected = payload.get("notification_recipients")
            if raw_selected is None:
                recipients = list(configured_recipients)
            elif not isinstance(raw_selected, list):
                raise AuthError(400, "invalid_notification_recipients", "请选择有效的通知邮箱。")
            else:
                recipients = []
                for raw_email in raw_selected:
                    email = self.normalize_email(raw_email)
                    if email not in configured_recipients:
                        raise AuthError(400, "unknown_notification_recipient", "所选邮箱不在已保存的通知列表中。")
                    if email not in recipients:
                        recipients.append(email)
            connection.execute(
                "INSERT INTO investment_transactions(public_id, account_id, transaction_type, trade_date, trade_time, symbol, "
                "quantity, unit_price, amount, fee, tax, fee_mode, note, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    public_id,
                    values["account_db_id"],
                    values["transaction_type"],
                    values["trade_date"],
                    values["trade_time"],
                    values["symbol"],
                    values["quantity"],
                    values["unit_price"],
                    values["amount"],
                    values["fee"],
                    values["tax"],
                    values["fee_mode"],
                    values["note"],
                    now,
                    now,
                ),
            )
            accounts = self._investment_accounts(connection)
            rows = self._investment_rows(connection)
            self._calculate_investment_state(accounts, rows)
            row = next(item for item in rows if str(item["public_id"]) == public_id)
            transaction = self._investment_transaction_payload(row)
        self.audit("investment_transaction_created", ip, user_id=int(owner["id"]), detail=public_id)
        notification = {"status": "skipped", "recipient_count": 0, "failed_count": 0}
        should_notify = (
            send_email
            and transaction["transaction_type"] in {"buy", "sell"}
            and bool(recipients)
        )
        if should_notify and not self.mailer.available:
            notification = {
                "status": "unavailable",
                "recipient_count": len(recipients),
                "failed_count": len(recipients),
            }
        elif should_notify:
            try:
                delivery = self.mailer.send_investment_trade(
                    recipients, str(row["account_name"]), transaction
                )
                delivered = int(delivery.get("delivered", 0))
                failed = int(delivery.get("failed", 0))
                status = "sent" if failed == 0 else "partial" if delivered else "failed"
                notification = {
                    "status": status,
                    "recipient_count": delivered,
                    "failed_count": failed,
                }
            except Exception as error:
                notification = {
                    "status": "failed",
                    "recipient_count": 0,
                    "failed_count": len(recipients),
                }
                self.audit(
                    "investment_trade_notification_failed",
                    ip,
                    user_id=int(owner["id"]),
                    detail=f"{public_id}:{type(error).__name__}",
                )
        return {"ok": True, "transaction": transaction, "notification": notification}

    def update_investment_transaction(
        self,
        raw_token: str | None,
        public_id: str,
        payload: dict[str, Any],
        *,
        ip: str,
    ) -> dict[str, Any]:
        owner = self.require_owner(raw_token)
        try:
            normalized_id = str(uuid.UUID(public_id))
        except (ValueError, AttributeError) as error:
            raise AuthError(404, "investment_transaction_not_found", "没有找到这条流水。") from error
        now = utc_now()
        with self.database.connect() as connection:
            values = self.normalize_investment_transaction(payload, connection=connection)
            cursor = connection.execute(
                "UPDATE investment_transactions SET account_id = ?, transaction_type = ?, trade_date = ?, trade_time = ?, symbol = ?, "
                "quantity = ?, unit_price = ?, amount = ?, fee = ?, tax = ?, fee_mode = ?, note = ?, updated_at = ? "
                "WHERE public_id = ?",
                (
                    values["account_db_id"], values["transaction_type"], values["trade_date"], values["trade_time"], values["symbol"],
                    values["quantity"], values["unit_price"], values["amount"], values["fee"], values["tax"],
                    values["fee_mode"], values["note"], now, normalized_id,
                ),
            )
            if cursor.rowcount != 1:
                raise AuthError(404, "investment_transaction_not_found", "没有找到这条流水。")
            accounts = self._investment_accounts(connection)
            rows = self._investment_rows(connection)
            self._calculate_investment_state(accounts, rows)
            row = next(item for item in rows if str(item["public_id"]) == normalized_id)
        self.audit("investment_transaction_updated", ip, user_id=int(owner["id"]), detail=normalized_id)
        return {"ok": True, "transaction": self._investment_transaction_payload(row)}

    def delete_investment_transaction(
        self, raw_token: str | None, public_id: str, *, ip: str
    ) -> dict[str, Any]:
        owner = self.require_owner(raw_token)
        try:
            normalized_id = str(uuid.UUID(public_id))
        except (ValueError, AttributeError) as error:
            raise AuthError(404, "investment_transaction_not_found", "没有找到这条流水。") from error
        with self.database.connect() as connection:
            cursor = connection.execute(
                "DELETE FROM investment_transactions WHERE public_id = ?", (normalized_id,)
            )
            if cursor.rowcount != 1:
                raise AuthError(404, "investment_transaction_not_found", "没有找到这条流水。")
            self._calculate_investment_state(
                self._investment_accounts(connection), self._investment_rows(connection)
            )
        self.audit("investment_transaction_deleted", ip, user_id=int(owner["id"]), detail=normalized_id)
        return {"ok": True, "message": "流水已删除。"}

    def update_investment_account(
        self,
        raw_token: str | None,
        public_id: str,
        payload: dict[str, Any],
        *,
        ip: str,
    ) -> dict[str, Any]:
        owner = self.require_owner(raw_token)
        try:
            normalized_id = str(uuid.UUID(public_id))
        except (ValueError, AttributeError) as error:
            raise AuthError(404, "investment_account_not_found", "没有找到这个账户。") from error
        name = self.normalize_optional_text(
            payload.get("name"), maximum=48, field="investment_account_name"
        )
        if not name:
            raise AuthError(400, "invalid_investment_account_name", "请输入账户名称。")
        now = utc_now()
        with self.database.connect() as connection:
            cursor = connection.execute(
                "UPDATE investment_accounts SET name = ?, updated_at = ? WHERE public_id = ?",
                (name, now, normalized_id),
            )
        if cursor.rowcount != 1:
            raise AuthError(404, "investment_account_not_found", "没有找到这个账户。")
        self.audit("investment_account_updated", ip, user_id=int(owner["id"]), detail=normalized_id)
        return {"ok": True, "account": {"id": normalized_id, "name": name}}

    def normalize_site_message_text(
        self,
        raw_value: Any,
        *,
        maximum: int,
        field: str,
        required: bool = True,
        multiline: bool = True,
    ) -> str:
        if not isinstance(raw_value, str):
            if required:
                raise AuthError(400, f"invalid_{field}", "请输入站内信内容。")
            return ""
        value = raw_value.replace("\r\n", "\n").replace("\r", "\n").strip()
        if required and not value:
            raise AuthError(400, f"invalid_{field}", "请输入站内信内容。")
        if len(value) > maximum:
            raise AuthError(400, f"{field}_too_long", f"内容不能超过 {maximum} 个字符。")
        allowed_controls = {"\n", "\t"} if multiline else set()
        if any(
            unicodedata.category(character).startswith("C") and character not in allowed_controls
            for character in value
        ):
            raise AuthError(400, f"invalid_{field}", "内容包含无效字符。")
        return value

    def normalize_site_message_link(self, raw_url: Any) -> str:
        value = self.normalize_site_message_text(
            raw_url if raw_url is not None else "",
            maximum=SITE_MESSAGE_LINK_MAX_LENGTH,
            field="site_message_link",
            required=False,
            multiline=False,
        )
        if not value:
            return ""
        if "\\" in value:
            raise AuthError(400, "invalid_site_message_link", "链接地址无效。")
        if value.startswith("/") and not value.startswith("//"):
            return value
        try:
            parsed = urlsplit(value)
        except ValueError as error:
            raise AuthError(400, "invalid_site_message_link", "链接地址无效。") from error
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            raise AuthError(400, "invalid_site_message_link", "链接必须是站内路径或完整的 HTTPS 地址。")
        return parsed.geturl()

    def normalize_site_message_payload(
        self,
        payload: dict[str, Any],
        connection: sqlite3.Connection,
        *,
        was_published: bool = False,
    ) -> dict[str, Any]:
        title = self.normalize_site_message_text(
            payload.get("title"),
            maximum=SITE_MESSAGE_TITLE_MAX_LENGTH,
            field="site_message_title",
            multiline=False,
        )
        body = self.normalize_site_message_text(
            payload.get("body"), maximum=SITE_MESSAGE_BODY_MAX_LENGTH, field="site_message_body"
        )
        audience = str(payload.get("audience") or "all").strip().lower()
        if audience not in {"all", "selected"}:
            raise AuthError(400, "invalid_site_message_audience", "请选择有效的站内信接收范围。")
        status = str(payload.get("status") or "draft").strip().lower()
        if status not in {"draft", "published"}:
            raise AuthError(400, "invalid_site_message_status", "请选择草稿或发布状态。")
        if was_published and status != "published":
            raise AuthError(409, "published_message_cannot_be_draft", "已发布的站内信不能恢复为草稿。")
        send_email = payload.get("send_email_on_publish", False)
        if not isinstance(send_email, bool):
            raise AuthError(400, "invalid_site_message_email_choice", "同步邮件选项无效。")
        raw_user_ids = payload.get("selected_user_ids", [])
        if not isinstance(raw_user_ids, list):
            raise AuthError(400, "invalid_site_message_recipients", "请选择有效的站内信收件人。")
        selected_rows: list[sqlite3.Row] = []
        seen: set[str] = set()
        if audience == "selected":
            if not raw_user_ids:
                raise AuthError(400, "site_message_recipients_required", "指定用户模式至少需要选择一位收件人。")
            if len(raw_user_ids) > 500:
                raise AuthError(400, "too_many_site_message_recipients", "一次最多选择 500 位站内信收件人。")
            for raw_user_id in raw_user_ids:
                try:
                    user_id = str(uuid.UUID(str(raw_user_id)))
                except (ValueError, AttributeError) as error:
                    raise AuthError(400, "invalid_site_message_recipient", "站内信收件人无效。") from error
                if user_id in seen:
                    continue
                row = connection.execute(
                    "SELECT id, public_id, email, display_name FROM users WHERE public_id = ? AND status = 'active'",
                    (user_id,),
                ).fetchone()
                if row is None:
                    raise AuthError(400, "unknown_site_message_recipient", "所选站内信收件人不存在或不可用。")
                seen.add(user_id)
                selected_rows.append(row)
        return {
            "title": title,
            "body": body,
            "link_url": self.normalize_site_message_link(payload.get("link_url")),
            "audience": audience,
            "status": status,
            "send_email_on_publish": send_email,
            "selected_rows": selected_rows,
        }

    @staticmethod
    def _site_message_payload(
        row: sqlite3.Row,
        *,
        selected_user_ids: list[str] | None = None,
        is_read: bool | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "id": str(row["public_id"]),
            "title": str(row["title"]),
            "body": str(row["body"]),
            "link_url": str(row["link_url"] or ""),
            "audience": str(row["audience"]),
            "status": str(row["status"]),
            "send_email_on_publish": bool(row["send_email_on_publish"]),
            "published_at": int(row["published_at"]) if row["published_at"] is not None else None,
            "email_sent_at": int(row["email_sent_at"]) if row["email_sent_at"] is not None else None,
            "email_delivery_count": int(row["email_delivery_count"]),
            "created_at": int(row["created_at"]),
            "updated_at": int(row["updated_at"]),
            "author_name": str(row["author_name"]),
        }
        if selected_user_ids is not None:
            payload["selected_user_ids"] = selected_user_ids
        if is_read is not None:
            payload["is_read"] = is_read
        return payload

    @staticmethod
    def _site_message_recipient_rows(
        connection: sqlite3.Connection, message_id: int, audience: str
    ) -> list[sqlite3.Row]:
        if audience == "all":
            return connection.execute(
                "SELECT id, public_id, email, display_name FROM users "
                "WHERE status = 'active' AND email_verified_at IS NOT NULL ORDER BY id"
            ).fetchall()
        return connection.execute(
            "SELECT users.id, users.public_id, users.email, users.display_name FROM site_message_recipients "
            "JOIN users ON users.id = site_message_recipients.user_id "
            "WHERE site_message_recipients.message_id = ? AND users.status = 'active' "
            "AND users.email_verified_at IS NOT NULL ORDER BY users.id",
            (message_id,),
        ).fetchall()

    def _deliver_published_site_message(
        self,
        message_id: int,
        message: dict[str, Any],
        recipients: list[sqlite3.Row],
        *,
        ip: str,
        owner_id: int,
    ) -> dict[str, Any]:
        if not message["send_email_on_publish"]:
            return {"status": "skipped", "recipient_count": 0, "failed_count": 0}
        if not recipients or not self.mailer.available:
            return {
                "status": "unavailable" if recipients else "skipped",
                "recipient_count": 0,
                "failed_count": len(recipients),
            }
        if len(recipients) > SITE_MESSAGE_EMAIL_MAX_RECIPIENTS:
            self.audit(
                "site_message_email_failed",
                ip,
                user_id=owner_id,
                detail=f"{message['id']}:too_many_recipients:{len(recipients)}",
            )
            return {"status": "failed", "recipient_count": 0, "failed_count": len(recipients)}
        try:
            delivery = self.mailer.send_site_message(
                [(str(row["email"]), str(row["display_name"])) for row in recipients],
                str(message["title"]),
                str(message["body"]),
                str(message["link_url"]),
            )
        except Exception as error:
            self.audit(
                "site_message_email_failed",
                ip,
                user_id=owner_id,
                detail=f"{message['id']}:{type(error).__name__}",
            )
            return {"status": "failed", "recipient_count": 0, "failed_count": len(recipients)}
        delivered = int(delivery.get("delivered", 0))
        failed = int(delivery.get("failed", 0))
        try:
            with self.database.connect() as connection:
                connection.execute(
                    "UPDATE site_messages SET email_sent_at = ?, email_delivery_count = ? WHERE id = ?",
                    (utc_now() if delivered else None, delivered, message_id),
                )
        except Exception as error:
            self.audit(
                "site_message_email_tracking_failed",
                ip,
                user_id=owner_id,
                detail=f"{message['id']}:{type(error).__name__}",
            )
        return {
            "status": "sent" if failed == 0 else "partial" if delivered else "failed",
            "recipient_count": delivered,
            "failed_count": failed,
        }

    def list_site_messages(self, raw_token: str | None) -> dict[str, Any]:
        user = self.require_session(raw_token)
        with self.database.connect() as connection:
            rows = connection.execute(
                "SELECT site_messages.*, authors.display_name AS author_name, "
                "CASE WHEN site_message_reads.message_id IS NULL THEN 0 ELSE 1 END AS is_read "
                "FROM site_messages JOIN users AS authors ON authors.id = site_messages.author_user_id "
                "LEFT JOIN site_message_reads ON site_message_reads.message_id = site_messages.id "
                "AND site_message_reads.user_id = ? WHERE site_messages.status = 'published' "
                "AND (site_messages.audience = 'all' OR EXISTS (SELECT 1 FROM site_message_recipients "
                "WHERE site_message_recipients.message_id = site_messages.id "
                "AND site_message_recipients.user_id = ?)) "
                "ORDER BY site_messages.published_at DESC, site_messages.id DESC LIMIT 100",
                (int(user["id"]), int(user["id"])),
            ).fetchall()
        messages = []
        for row in rows:
            messages.append(
                {
                    "id": str(row["public_id"]),
                    "title": str(row["title"]),
                    "body": str(row["body"]),
                    "link_url": str(row["link_url"] or ""),
                    "published_at": int(row["published_at"]),
                    "author_name": str(row["author_name"]),
                    "is_read": bool(row["is_read"]),
                }
            )
        return {
            "messages": messages,
            "unread_count": sum(1 for message in messages if not message["is_read"]),
        }

    def mark_site_message_read(
        self, raw_token: str | None, public_id: str, *, ip: str
    ) -> dict[str, Any]:
        user = self.require_session(raw_token)
        try:
            normalized_id = str(uuid.UUID(public_id))
        except (ValueError, AttributeError) as error:
            raise AuthError(404, "site_message_not_found", "没有找到这封站内信。") from error
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT id, audience FROM site_messages WHERE public_id = ? AND status = 'published'",
                (normalized_id,),
            ).fetchone()
            if row is None:
                raise AuthError(404, "site_message_not_found", "没有找到这封站内信。")
            eligible = str(row["audience"]) == "all" or connection.execute(
                "SELECT 1 FROM site_message_recipients WHERE message_id = ? AND user_id = ?",
                (int(row["id"]), int(user["id"])),
            ).fetchone() is not None
            if not eligible:
                raise AuthError(404, "site_message_not_found", "没有找到这封站内信。")
            connection.execute(
                "INSERT INTO site_message_reads(message_id, user_id, read_at) VALUES (?, ?, ?) "
                "ON CONFLICT(message_id, user_id) DO UPDATE SET read_at = excluded.read_at",
                (int(row["id"]), int(user["id"]), utc_now()),
            )
        self.audit("site_message_read", ip, user_id=int(user["id"]), detail=normalized_id)
        return {"ok": True, "message_id": normalized_id}

    def list_site_messages_admin(self, raw_token: str | None) -> dict[str, Any]:
        self.require_owner(raw_token)
        with self.database.connect() as connection:
            users = connection.execute(
                "SELECT public_id, email, display_name, role FROM users WHERE status = 'active' ORDER BY display_name, email"
            ).fetchall()
            rows = connection.execute(
                "SELECT site_messages.*, authors.display_name AS author_name FROM site_messages "
                "JOIN users AS authors ON authors.id = site_messages.author_user_id "
                "ORDER BY site_messages.created_at DESC, site_messages.id DESC"
            ).fetchall()
            messages = []
            for row in rows:
                selected_ids = [
                    str(item["public_id"])
                    for item in connection.execute(
                        "SELECT users.public_id FROM site_message_recipients JOIN users "
                        "ON users.id = site_message_recipients.user_id WHERE site_message_recipients.message_id = ? "
                        "ORDER BY users.display_name, users.email",
                        (int(row["id"]),),
                    ).fetchall()
                ]
                messages.append(self._site_message_payload(row, selected_user_ids=selected_ids))
        return {
            "users": [
                {
                    "id": str(row["public_id"]),
                    "email": str(row["email"]),
                    "display_name": str(row["display_name"]),
                    "role": str(row["role"]),
                }
                for row in users
            ],
            "messages": messages,
            "mail_available": self.mailer.available,
        }

    def create_site_message(
        self, raw_token: str | None, payload: dict[str, Any], *, ip: str
    ) -> dict[str, Any]:
        owner = self.require_owner(raw_token)
        now = utc_now()
        public_id = str(uuid.uuid4())
        with self.database.connect() as connection:
            values = self.normalize_site_message_payload(payload, connection)
            published_at = now if values["status"] == "published" else None
            cursor = connection.execute(
                "INSERT INTO site_messages(public_id, author_user_id, title, body, link_url, audience, status, "
                "send_email_on_publish, published_at, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    public_id, int(owner["id"]), values["title"], values["body"], values["link_url"],
                    values["audience"], values["status"], 1 if values["send_email_on_publish"] else 0,
                    published_at, now, now,
                ),
            )
            message_id = int(cursor.lastrowid)
            if values["audience"] == "selected":
                connection.executemany(
                    "INSERT INTO site_message_recipients(message_id, user_id) VALUES (?, ?)",
                    [(message_id, int(row["id"])) for row in values["selected_rows"]],
                )
            recipient_rows = self._site_message_recipient_rows(connection, message_id, values["audience"])
            row = connection.execute(
                "SELECT site_messages.*, users.display_name AS author_name FROM site_messages "
                "JOIN users ON users.id = site_messages.author_user_id WHERE site_messages.id = ?",
                (message_id,),
            ).fetchone()
            selected_ids = [str(item["public_id"]) for item in values["selected_rows"]]
            message = self._site_message_payload(row, selected_user_ids=selected_ids)
        notification = {"status": "skipped", "recipient_count": 0, "failed_count": 0}
        if values["status"] == "published":
            notification = self._deliver_published_site_message(
                message_id,
                message,
                recipient_rows,
                ip=ip,
                owner_id=int(owner["id"]),
            )
        self.audit("site_message_created", ip, user_id=int(owner["id"]), detail=public_id)
        return {"ok": True, "message": message, "notification": notification}

    def update_site_message(
        self, raw_token: str | None, public_id: str, payload: dict[str, Any], *, ip: str
    ) -> dict[str, Any]:
        owner = self.require_owner(raw_token)
        try:
            normalized_id = str(uuid.UUID(public_id))
        except (ValueError, AttributeError) as error:
            raise AuthError(404, "site_message_not_found", "没有找到这封站内信。") from error
        now = utc_now()
        with self.database.connect() as connection:
            existing = connection.execute(
                "SELECT * FROM site_messages WHERE public_id = ?", (normalized_id,)
            ).fetchone()
            if existing is None:
                raise AuthError(404, "site_message_not_found", "没有找到这封站内信。")
            was_published = str(existing["status"]) == "published"
            values = self.normalize_site_message_payload(
                payload, connection, was_published=was_published
            )
            publishes_now = not was_published and values["status"] == "published"
            published_at = int(existing["published_at"]) if existing["published_at"] is not None else (now if publishes_now else None)
            connection.execute(
                "UPDATE site_messages SET title = ?, body = ?, link_url = ?, audience = ?, status = ?, "
                "send_email_on_publish = ?, published_at = ?, updated_at = ? WHERE id = ?",
                (
                    values["title"], values["body"], values["link_url"], values["audience"], values["status"],
                    1 if values["send_email_on_publish"] else 0, published_at, now, int(existing["id"]),
                ),
            )
            connection.execute(
                "DELETE FROM site_message_recipients WHERE message_id = ?", (int(existing["id"]),)
            )
            if values["audience"] == "selected":
                connection.executemany(
                    "INSERT INTO site_message_recipients(message_id, user_id) VALUES (?, ?)",
                    [(int(existing["id"]), int(row["id"])) for row in values["selected_rows"]],
                )
            recipient_rows = self._site_message_recipient_rows(
                connection, int(existing["id"]), values["audience"]
            )
            row = connection.execute(
                "SELECT site_messages.*, users.display_name AS author_name FROM site_messages "
                "JOIN users ON users.id = site_messages.author_user_id WHERE site_messages.id = ?",
                (int(existing["id"]),),
            ).fetchone()
            selected_ids = [str(item["public_id"]) for item in values["selected_rows"]]
            message = self._site_message_payload(row, selected_user_ids=selected_ids)
        notification = {"status": "skipped", "recipient_count": 0, "failed_count": 0}
        if publishes_now:
            notification = self._deliver_published_site_message(
                int(existing["id"]),
                message,
                recipient_rows,
                ip=ip,
                owner_id=int(owner["id"]),
            )
        self.audit("site_message_updated", ip, user_id=int(owner["id"]), detail=normalized_id)
        return {"ok": True, "message": message, "notification": notification}

    def delete_site_message(
        self, raw_token: str | None, public_id: str, *, ip: str
    ) -> dict[str, Any]:
        owner = self.require_owner(raw_token)
        try:
            normalized_id = str(uuid.UUID(public_id))
        except (ValueError, AttributeError) as error:
            raise AuthError(404, "site_message_not_found", "没有找到这封站内信。") from error
        with self.database.connect() as connection:
            cursor = connection.execute(
                "DELETE FROM site_messages WHERE public_id = ?", (normalized_id,)
            )
            if cursor.rowcount != 1:
                raise AuthError(404, "site_message_not_found", "没有找到这封站内信。")
        self.audit("site_message_deleted", ip, user_id=int(owner["id"]), detail=normalized_id)
        return {"ok": True, "message": "站内信已删除。"}

    @staticmethod
    def _backer_payload(row: sqlite3.Row, *, admin: bool = False) -> dict[str, Any]:
        amount = format(Decimal(int(row["amount_minor"])) / 100, ".2f").rstrip("0").rstrip(".")
        payload: dict[str, Any] = {
            "id": str(row["public_id"]),
            "display_name": str(row["display_name"]),
            "amount": amount,
            "currency": str(row["currency"]),
            "website_url": str(row["website_url"] or ""),
            "note": str(row["note"] or ""),
        }
        if admin:
            payload.update(
                {
                    "display_order": int(row["display_order"]),
                    "visible": bool(row["visible"]),
                    "created_at": int(row["created_at"]),
                    "updated_at": int(row["updated_at"]),
                }
            )
        return payload

    def list_backers(self) -> dict[str, Any]:
        with self.database.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM backers WHERE visible = 1 "
                "ORDER BY display_order ASC, created_at ASC, id ASC"
            ).fetchall()
        return {"backers": [self._backer_payload(row) for row in rows]}

    def list_backers_admin(self, raw_token: str | None) -> dict[str, Any]:
        self.require_owner(raw_token)
        with self.database.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM backers ORDER BY display_order ASC, created_at ASC, id ASC"
            ).fetchall()
        return {"backers": [self._backer_payload(row, admin=True) for row in rows]}

    def create_backer(
        self,
        raw_token: str | None,
        payload: dict[str, Any],
        *,
        ip: str,
    ) -> dict[str, Any]:
        owner = self.require_owner(raw_token)
        values = self.normalize_backer_payload(payload)
        public_id = str(uuid.uuid4())
        now = utc_now()
        with self.database.connect() as connection:
            connection.execute(
                "INSERT INTO backers(public_id, display_name, amount_minor, currency, website_url, "
                "note, display_order, visible, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    public_id,
                    values["display_name"],
                    values["amount_minor"],
                    values["currency"],
                    values["website_url"],
                    values["note"],
                    values["display_order"],
                    values["visible"],
                    now,
                    now,
                ),
            )
            row = connection.execute(
                "SELECT * FROM backers WHERE public_id = ?", (public_id,)
            ).fetchone()
        self.audit("backer_created", ip, user_id=int(owner["id"]), detail=public_id)
        return {"ok": True, "backer": self._backer_payload(row, admin=True)}

    def update_backer(
        self,
        raw_token: str | None,
        public_id: str,
        payload: dict[str, Any],
        *,
        ip: str,
    ) -> dict[str, Any]:
        owner = self.require_owner(raw_token)
        try:
            normalized_id = str(uuid.UUID(public_id))
        except (ValueError, AttributeError) as error:
            raise AuthError(404, "backer_not_found", "没有找到这条赞助记录。") from error
        values = self.normalize_backer_payload(payload)
        now = utc_now()
        with self.database.connect() as connection:
            cursor = connection.execute(
                "UPDATE backers SET display_name = ?, amount_minor = ?, currency = ?, website_url = ?, "
                "note = ?, display_order = ?, visible = ?, updated_at = ? WHERE public_id = ?",
                (
                    values["display_name"],
                    values["amount_minor"],
                    values["currency"],
                    values["website_url"],
                    values["note"],
                    values["display_order"],
                    values["visible"],
                    now,
                    normalized_id,
                ),
            )
            if cursor.rowcount != 1:
                raise AuthError(404, "backer_not_found", "没有找到这条赞助记录。")
            row = connection.execute(
                "SELECT * FROM backers WHERE public_id = ?", (normalized_id,)
            ).fetchone()
        self.audit("backer_updated", ip, user_id=int(owner["id"]), detail=normalized_id)
        return {"ok": True, "backer": self._backer_payload(row, admin=True)}

    def delete_backer(self, raw_token: str | None, public_id: str, *, ip: str) -> dict[str, Any]:
        owner = self.require_owner(raw_token)
        try:
            normalized_id = str(uuid.UUID(public_id))
        except (ValueError, AttributeError) as error:
            raise AuthError(404, "backer_not_found", "没有找到这条赞助记录。") from error
        with self.database.connect() as connection:
            cursor = connection.execute("DELETE FROM backers WHERE public_id = ?", (normalized_id,))
        if cursor.rowcount != 1:
            raise AuthError(404, "backer_not_found", "没有找到这条赞助记录。")
        self.audit("backer_deleted", ip, user_id=int(owner["id"]), detail=normalized_id)
        return {"ok": True, "message": "赞助记录已删除。"}

    def seed_backers(self, entries: list[dict[str, Any]]) -> int:
        inserted = 0
        now = utc_now()
        with self.database.connect() as connection:
            for payload in entries:
                values = self.normalize_backer_payload(payload)
                existing = connection.execute(
                    "SELECT id FROM backers WHERE display_name = ? AND currency = ?",
                    (values["display_name"], values["currency"]),
                ).fetchone()
                if existing is not None:
                    continue
                connection.execute(
                    "INSERT INTO backers(public_id, display_name, amount_minor, currency, website_url, "
                    "note, display_order, visible, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        str(uuid.uuid4()),
                        values["display_name"],
                        values["amount_minor"],
                        values["currency"],
                        values["website_url"],
                        values["note"],
                        values["display_order"],
                        values["visible"],
                        now,
                        now,
                    ),
                )
                inserted += 1
        return inserted

    def _guestbook_entry_payload(
        self,
        row: sqlite3.Row,
        *,
        viewer_id: int | None = None,
        viewer_role: str = "",
    ) -> dict[str, Any]:
        return {
            "id": str(row["public_id"]),
            "body": str(row["body"]),
            "created_at": int(row["created_at"]),
            "author": {
                "id": str(row["author_public_id"]),
                "display_name": str(row["display_name"]),
                "avatar_url": str(row["avatar_url"] or ""),
            },
            "can_delete": viewer_id == int(row["user_id"])
            or viewer_role in {"moderator", "owner"},
        }

    def list_guestbook(self, raw_token: str | None, *, limit: int = 40) -> dict[str, Any]:
        viewer = self.get_session(raw_token)
        viewer_id = int(viewer["id"]) if viewer is not None else None
        viewer_role = str(viewer["role"]) if viewer is not None else ""
        safe_limit = max(1, min(int(limit), 60))
        with self.database.connect() as connection:
            rows = connection.execute(
                "SELECT guestbook_entries.*, users.public_id AS author_public_id, "
                "users.display_name, users.avatar_url "
                "FROM guestbook_entries JOIN users ON users.id = guestbook_entries.user_id "
                "WHERE users.status = 'active' ORDER BY guestbook_entries.id DESC LIMIT ?",
                (safe_limit,),
            ).fetchall()
        return {
            "entries": [
                self._guestbook_entry_payload(
                    row,
                    viewer_id=viewer_id,
                    viewer_role=viewer_role,
                )
                for row in rows
            ]
        }

    def create_guestbook_entry(
        self,
        raw_token: str | None,
        payload: dict[str, Any],
        *,
        ip: str,
    ) -> dict[str, Any]:
        session = self.require_session(raw_token)
        body = self.normalize_guestbook_body(payload.get("body"))
        rate_key = str(session["id"])
        self.rate_limit("guestbook-user-minute", rate_key, limit=4, window_seconds=60)
        self.rate_limit("guestbook-user-hour", rate_key, limit=20, window_seconds=60 * 60)
        self.rate_limit("guestbook-ip-minute", ip, limit=10, window_seconds=60)
        public_id = str(uuid.uuid4())
        now = utc_now()
        with self.database.connect() as connection:
            cursor = connection.execute(
                "INSERT INTO guestbook_entries(public_id, user_id, body, created_at) "
                "VALUES (?, ?, ?, ?)",
                (public_id, session["id"], body, now),
            )
            row = connection.execute(
                "SELECT guestbook_entries.*, users.public_id AS author_public_id, "
                "users.display_name, users.avatar_url "
                "FROM guestbook_entries JOIN users ON users.id = guestbook_entries.user_id "
                "WHERE guestbook_entries.id = ?",
                (cursor.lastrowid,),
            ).fetchone()
        if row is None:
            raise AuthError(503, "service_unavailable", "留言服务暂时不可用。")
        self.audit("guestbook_created", ip, user_id=int(session["id"]), detail=public_id)
        return {
            "ok": True,
            "entry": self._guestbook_entry_payload(
                row,
                viewer_id=int(session["id"]),
                viewer_role=str(session["role"]),
            ),
        }

    def delete_guestbook_entry(
        self,
        raw_token: str | None,
        public_id: str,
        *,
        ip: str,
    ) -> dict[str, Any]:
        session = self.require_session(raw_token)
        if not isinstance(public_id, str) or not 1 <= len(public_id) <= 64:
            raise AuthError(404, "guestbook_entry_not_found", "没有找到这条留言。")
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT id, user_id FROM guestbook_entries WHERE public_id = ?",
                (public_id,),
            ).fetchone()
            if row is None:
                raise AuthError(404, "guestbook_entry_not_found", "没有找到这条留言。")
            allowed = int(row["user_id"]) == int(session["id"]) or str(session["role"]) in {
                "moderator",
                "owner",
            }
            if not allowed:
                raise AuthError(403, "guestbook_delete_forbidden", "你不能删除这条留言。")
            connection.execute("DELETE FROM guestbook_entries WHERE id = ?", (row["id"],))
        self.audit("guestbook_deleted", ip, user_id=int(session["id"]), detail=public_id)
        return {"ok": True, "message": "留言已删除。"}

    def change_password(
        self,
        raw_token: str | None,
        payload: dict[str, Any],
        *,
        ip: str,
        user_agent: str,
    ) -> tuple[dict[str, Any], str]:
        session = self.require_session(raw_token)
        current_password = payload.get("current_password")
        if not isinstance(current_password, str) or not self.passwords.verify(
            str(session["password_hash"]),
            current_password,
        ):
            raise AuthError(400, "invalid_current_password", "当前密码不正确。")
        new_password = self.passwords.validate(
            payload.get("password"),
            email=str(session["email"]),
        )
        if hmac.compare_digest(current_password, new_password):
            raise AuthError(400, "password_unchanged", "新密码不能与当前密码相同。")
        now = utc_now()
        with self.database.connect() as connection:
            connection.execute(
                "UPDATE users SET password_hash = ?, password_changed_at = ?, updated_at = ? WHERE id = ?",
                (self.passwords.hash(new_password), now, now, session["id"]),
            )
            connection.execute("DELETE FROM sessions WHERE user_id = ?", (session["id"],))
        session_token = self.create_session(
            int(session["id"]),
            ip=ip,
            user_agent=user_agent,
            remember=False,
        )
        self.audit("password_changed", ip, user_id=int(session["id"]))
        return {"ok": True, "message": "密码已更新，其他设备已退出。"}, session_token

    def user_payload(self, user: sqlite3.Row) -> dict[str, Any]:
        with self.database.connect() as connection:
            identities = connection.execute(
                "SELECT provider, provider_email, created_at FROM oauth_identities WHERE user_id = ? ORDER BY provider",
                (user["id"],),
            ).fetchall()
        return {
            "id": str(user["public_id"]),
            "username": str(user["public_id"]),
            "display_name": str(user["display_name"]),
            "avatar_url": str(user["avatar_url"] or ""),
            "email": str(user["email"]),
            "email_verified": user["email_verified_at"] is not None,
            "bio": str(user["bio"] or ""),
            "location": str(user["location"] or ""),
            "website_url": str(user["website_url"] or ""),
            "phone": str(user["phone_e164"] or ""),
            "phone_verified": user["phone_verified_at"] is not None,
            "connections": [
                {
                    "provider": str(identity["provider"]),
                    "email": str(identity["provider_email"]),
                    "connected_at": int(identity["created_at"]),
                }
                for identity in identities
            ],
            "role": str(user["role"]),
            "groups": [str(user["role"])],
        }

    def session_payload(self, raw_token: str | None) -> dict[str, Any]:
        session = self.get_session(raw_token)
        if session is None:
            return {"authenticated": False}
        return {
            "authenticated": True,
            "provider": "duskrain-account",
            "user": self.user_payload(session),
            "session": {
                "id": str(session["session_public_id"]),
                "expires_at": int(session["expires_at"]),
                "remember": bool(session["remember"]),
                "device_label": str(session["device_label"]),
            },
        }

    def public_config(self) -> dict[str, Any]:
        return {
            "service": SERVICE_NAME,
            "version": SERVICE_VERSION,
            "registration_enabled": self.config.registration_enabled,
            "registration_available": self.config.registration_enabled
            and (not self.config.require_email_verification or self.mailer.available),
            "email_delivery_available": self.mailer.available,
            "email_verification_required": self.config.require_email_verification,
            "password_min_length": PASSWORD_MIN_LENGTH,
            "password_max_length": PASSWORD_MAX_LENGTH,
            "oauth_providers": {
                "google": self.oauth_client.enabled("google"),
                "github": self.oauth_client.enabled("github"),
            },
        }

    def create_verified_user(
        self,
        *,
        email: str,
        display_name: str,
        password: str,
        role: str = "member",
    ) -> str:
        normalized_email = self.normalize_email(email)
        normalized_name = self.normalize_display_name(display_name)
        valid_password = self.passwords.validate(password, email=normalized_email)
        if role not in {"member", "moderator", "owner"}:
            raise ValueError("invalid role")
        now = utc_now()
        public_id = str(uuid.uuid4())
        with self.database.connect() as connection:
            connection.execute(
                "INSERT INTO users(public_id, email, display_name, password_hash, status, role, email_verified_at, created_at, updated_at, password_changed_at) "
                "VALUES (?, ?, ?, ?, 'active', ?, ?, ?, ?, ?)",
                (
                    public_id,
                    normalized_email,
                    normalized_name,
                    self.passwords.hash(valid_password),
                    role,
                    now,
                    now,
                    now,
                    now,
                ),
            )
        return public_id


def safe_client_ip(value: str) -> str:
    try:
        return str(ipaddress.ip_address(value.strip()))
    except ValueError:
        return "0.0.0.0"
