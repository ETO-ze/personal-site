#!/usr/bin/env python3
"""Loopback-only email authentication service for DuskRain."""

from __future__ import annotations

import argparse
import hmac
import json
import secrets
import sqlite3
import sys
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlencode, urlsplit

from auth_core import (
    AuthError,
    AuthService,
    Config,
    SERVICE_NAME,
    SERVICE_VERSION,
    safe_client_ip,
)


LOOPBACK_HOST = "127.0.0.1"
DEFAULT_PORT = 9095
MAX_JSON_BYTES = 32 * 1024
SESSION_COOKIE = "__Host-dr_session"
CSRF_COOKIE = "__Host-dr_csrf"


class AuthHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address: tuple[str, int], auth: AuthService) -> None:
        super().__init__(address, AuthHandler)
        self.auth = auth


class AuthHandler(BaseHTTPRequestHandler):
    server_version = f"{SERVICE_NAME}/{SERVICE_VERSION}"
    sys_version = ""

    @property
    def auth(self) -> AuthService:
        return self.server.auth  # type: ignore[attr-defined,no-any-return]

    def do_GET(self) -> None:  # noqa: N802
        self._dispatch("GET")

    def do_HEAD(self) -> None:  # noqa: N802
        self._dispatch("HEAD")

    def do_POST(self) -> None:  # noqa: N802
        self._dispatch("POST")

    def do_PATCH(self) -> None:  # noqa: N802
        self._dispatch("PATCH")

    def do_DELETE(self) -> None:  # noqa: N802
        self._dispatch("DELETE")

    def do_PUT(self) -> None:  # noqa: N802
        self._method_not_allowed()

    def do_OPTIONS(self) -> None:  # noqa: N802
        self._method_not_allowed()

    def _dispatch(self, method: str) -> None:
        parsed_url = urlsplit(self.path)
        path = parsed_url.path
        if path.startswith("/api/auth/"):
            path = path[len("/api/auth") :]
        query = parse_qs(parsed_url.query, keep_blank_values=True)
        send_body = method != "HEAD"
        try:
            if method in {"POST", "PATCH", "DELETE"}:
                self._validate_unsafe_request()

            if method in {"GET", "HEAD"} and path == "/healthz":
                self._json(
                    HTTPStatus.OK,
                    {
                        "status": "ok",
                        "service": SERVICE_NAME,
                        "version": SERVICE_VERSION,
                    },
                    send_body=send_body,
                )
                return

            if method in {"GET", "HEAD"} and path == "/config":
                self._json(HTTPStatus.OK, self.auth.public_config(), send_body=send_body)
                return

            if method in {"GET", "HEAD"} and path == "/csrf":
                token = secrets.token_urlsafe(32)
                self._json(
                    HTTPStatus.OK,
                    {"csrf_token": token},
                    send_body=send_body,
                    cookies=[self._csrf_cookie(token)],
                )
                return

            if method in {"GET", "HEAD"} and path == "/session":
                self._json(
                    HTTPStatus.OK,
                    self.auth.session_payload(self._cookie(SESSION_COOKIE)),
                    send_body=send_body,
                )
                return

            if method in {"GET", "HEAD"} and path == "/sessions":
                self._json(
                    HTTPStatus.OK,
                    self.auth.list_sessions(self._cookie(SESSION_COOKIE)),
                    send_body=send_body,
                )
                return

            if method in {"GET", "HEAD"} and path == "/backers":
                self._json(
                    HTTPStatus.OK,
                    self.auth.list_backers(),
                    send_body=send_body,
                )
                return

            if method in {"GET", "HEAD"} and path == "/investment/portfolio":
                self._json(
                    HTTPStatus.OK,
                    self.auth.list_investment_portfolio(),
                    send_body=send_body,
                )
                return

            if method in {"GET", "HEAD"} and path == "/admin/investment":
                self._json(
                    HTTPStatus.OK,
                    self.auth.list_investment_admin(self._cookie(SESSION_COOKIE)),
                    send_body=send_body,
                )
                return

            if method == "POST" and path == "/admin/investment/transactions":
                payload = self.auth.create_investment_transaction(
                    self._cookie(SESSION_COOKIE),
                    self._read_json(),
                    ip=self._client_ip(),
                )
                self._json(HTTPStatus.CREATED, payload)
                return

            if method == "PATCH" and path == "/admin/investment/notification-settings":
                payload = self.auth.update_investment_notification_recipients(
                    self._cookie(SESSION_COOKIE),
                    self._read_json(),
                    ip=self._client_ip(),
                )
                self._json(HTTPStatus.OK, payload)
                return

            investment_parts = path.strip("/").split("/")
            if (
                method == "PATCH"
                and len(investment_parts) == 4
                and investment_parts[:3] == ["admin", "investment", "accounts"]
            ):
                payload = self.auth.update_investment_account(
                    self._cookie(SESSION_COOKIE),
                    investment_parts[3],
                    self._read_json(),
                    ip=self._client_ip(),
                )
                self._json(HTTPStatus.OK, payload)
                return

            if (
                method in {"PATCH", "DELETE"}
                and len(investment_parts) == 4
                and investment_parts[:3] == ["admin", "investment", "transactions"]
            ):
                if method == "PATCH":
                    payload = self.auth.update_investment_transaction(
                        self._cookie(SESSION_COOKIE),
                        investment_parts[3],
                        self._read_json(),
                        ip=self._client_ip(),
                    )
                else:
                    payload = self.auth.delete_investment_transaction(
                        self._cookie(SESSION_COOKIE),
                        investment_parts[3],
                        ip=self._client_ip(),
                    )
                self._json(HTTPStatus.OK, payload)
                return

            if method in {"GET", "HEAD"} and path == "/admin/backers":
                self._json(
                    HTTPStatus.OK,
                    self.auth.list_backers_admin(self._cookie(SESSION_COOKIE)),
                    send_body=send_body,
                )
                return

            if method == "POST" and path == "/admin/backers":
                payload = self.auth.create_backer(
                    self._cookie(SESSION_COOKIE),
                    self._read_json(),
                    ip=self._client_ip(),
                )
                self._json(HTTPStatus.CREATED, payload)
                return

            if method in {"GET", "HEAD"} and path == "/messages":
                self._json(
                    HTTPStatus.OK,
                    self.auth.list_site_messages(self._cookie(SESSION_COOKIE)),
                    send_body=send_body,
                )
                return

            if method in {"GET", "HEAD"} and path == "/admin/messages":
                self._json(
                    HTTPStatus.OK,
                    self.auth.list_site_messages_admin(self._cookie(SESSION_COOKIE)),
                    send_body=send_body,
                )
                return

            if method == "POST" and path == "/admin/messages":
                payload = self.auth.create_site_message(
                    self._cookie(SESSION_COOKIE),
                    self._read_json(),
                    ip=self._client_ip(),
                )
                self._json(HTTPStatus.CREATED, payload)
                return

            message_parts = path.strip("/").split("/")
            if (
                method == "PATCH"
                and len(message_parts) == 3
                and message_parts[0] == "messages"
                and message_parts[2] == "read"
            ):
                payload = self.auth.mark_site_message_read(
                    self._cookie(SESSION_COOKIE),
                    message_parts[1],
                    ip=self._client_ip(),
                )
                self._json(HTTPStatus.OK, payload)
                return

            if (
                method in {"PATCH", "DELETE"}
                and len(message_parts) == 3
                and message_parts[:2] == ["admin", "messages"]
            ):
                if method == "PATCH":
                    payload = self.auth.update_site_message(
                        self._cookie(SESSION_COOKIE),
                        message_parts[2],
                        self._read_json(),
                        ip=self._client_ip(),
                    )
                else:
                    payload = self.auth.delete_site_message(
                        self._cookie(SESSION_COOKIE),
                        message_parts[2],
                        ip=self._client_ip(),
                    )
                self._json(HTTPStatus.OK, payload)
                return

            backer_parts = path.strip("/").split("/")
            if (
                method in {"PATCH", "DELETE"}
                and len(backer_parts) == 3
                and backer_parts[0] == "admin"
                and backer_parts[1] == "backers"
            ):
                if method == "PATCH":
                    payload = self.auth.update_backer(
                        self._cookie(SESSION_COOKIE),
                        backer_parts[2],
                        self._read_json(),
                        ip=self._client_ip(),
                    )
                else:
                    payload = self.auth.delete_backer(
                        self._cookie(SESSION_COOKIE),
                        backer_parts[2],
                        ip=self._client_ip(),
                    )
                self._json(HTTPStatus.OK, payload)
                return

            if method in {"GET", "HEAD"} and path == "/guestbook":
                self._json(
                    HTTPStatus.OK,
                    self.auth.list_guestbook(self._cookie(SESSION_COOKIE)),
                    send_body=send_body,
                )
                return

            if method == "POST" and path == "/guestbook":
                payload = self.auth.create_guestbook_entry(
                    self._cookie(SESSION_COOKIE),
                    self._read_json(),
                    ip=self._client_ip(),
                )
                self._json(HTTPStatus.CREATED, payload)
                return

            guestbook_parts = path.strip("/").split("/")
            if (
                method == "DELETE"
                and len(guestbook_parts) == 2
                and guestbook_parts[0] == "guestbook"
            ):
                payload = self.auth.delete_guestbook_entry(
                    self._cookie(SESSION_COOKIE),
                    guestbook_parts[1],
                    ip=self._client_ip(),
                )
                self._json(HTTPStatus.OK, payload)
                return

            oauth_parts = path.strip("/").split("/")
            if (
                method == "GET"
                and len(oauth_parts) == 3
                and oauth_parts[0] == "oauth"
                and oauth_parts[2] == "start"
            ):
                provider = oauth_parts[1]
                location = self.auth.start_oauth(
                    provider,
                    (query.get("next") or ["/account/"])[0],
                    ip=self._client_ip(),
                )
                self._redirect(location)
                return

            if (
                method == "GET"
                and len(oauth_parts) == 3
                and oauth_parts[0] == "oauth"
                and oauth_parts[2] == "connect"
            ):
                provider = oauth_parts[1]
                current = self.auth.require_session(self._cookie(SESSION_COOKIE))
                location = self.auth.start_oauth(
                    provider,
                    "/account/?connection=complete",
                    ip=self._client_ip(),
                    link_user_id=int(current["id"]),
                )
                self._redirect(location)
                return

            if (
                method == "GET"
                and len(oauth_parts) == 3
                and oauth_parts[0] == "oauth"
                and oauth_parts[2] == "callback"
            ):
                provider = oauth_parts[1]
                state = (query.get("state") or [""])[0]
                provider_error = (query.get("error") or [""])[0]
                if provider_error:
                    next_path = self.auth.cancel_oauth(
                        provider,
                        state,
                        ip=self._client_ip(),
                    )
                    self._redirect(
                        "/login/?"
                        + urlencode({"oauth_error": "access_denied", "next": next_path})
                    )
                    return
                payload, session_token, next_path = self.auth.complete_oauth(
                    provider,
                    state,
                    (query.get("code") or [""])[0],
                    ip=self._client_ip(),
                    user_agent=self.headers.get("User-Agent", ""),
                )
                if not payload.get("authenticated"):
                    raise AuthError(502, "oauth_login_failed", "一键登录没有完成。")
                self._redirect(
                    next_path,
                    cookies=[self._session_cookie(session_token, remember=True)],
                )
                return

            if method == "POST" and path == "/register":
                payload = self.auth.register(self._read_json(), ip=self._client_ip())
                self._json(HTTPStatus.ACCEPTED, payload)
                return

            if method == "POST" and path == "/verify-email":
                data = self._read_json()
                payload, session_token = self.auth.verify_email(
                    data.get("token"),
                    ip=self._client_ip(),
                    user_agent=self.headers.get("User-Agent", ""),
                )
                self._json(
                    HTTPStatus.OK,
                    payload,
                    cookies=[self._session_cookie(session_token, remember=False)],
                )
                return

            if method == "POST" and path == "/login":
                payload, session_token, remember = self.auth.login(
                    self._read_json(),
                    ip=self._client_ip(),
                    user_agent=self.headers.get("User-Agent", ""),
                )
                self._json(
                    HTTPStatus.OK,
                    payload,
                    cookies=[self._session_cookie(session_token, remember=remember)],
                )
                return

            if method == "POST" and path == "/logout":
                self.auth.destroy_session(
                    self._cookie(SESSION_COOKIE),
                    ip=self._client_ip(),
                )
                self._json(
                    HTTPStatus.OK,
                    {"ok": True},
                    cookies=[self._clear_session_cookie()],
                )
                return

            if method == "POST" and path == "/password/forgot":
                payload = self.auth.request_password_reset(
                    self._read_json(),
                    ip=self._client_ip(),
                )
                self._json(HTTPStatus.ACCEPTED, payload)
                return

            if method == "POST" and path == "/resend-verification":
                payload = self.auth.resend_verification(
                    self._read_json(),
                    ip=self._client_ip(),
                )
                self._json(HTTPStatus.ACCEPTED, payload)
                return

            if method == "POST" and path == "/password/reset":
                payload, session_token = self.auth.reset_password(
                    self._read_json(),
                    ip=self._client_ip(),
                    user_agent=self.headers.get("User-Agent", ""),
                )
                self._json(
                    HTTPStatus.OK,
                    payload,
                    cookies=[self._session_cookie(session_token, remember=False)],
                )
                return

            if method == "POST" and path == "/password/change":
                payload, session_token = self.auth.change_password(
                    self._cookie(SESSION_COOKIE),
                    self._read_json(),
                    ip=self._client_ip(),
                    user_agent=self.headers.get("User-Agent", ""),
                )
                self._json(
                    HTTPStatus.OK,
                    payload,
                    cookies=[self._session_cookie(session_token, remember=False)],
                )
                return

            if method == "PATCH" and path == "/profile":
                payload = self.auth.update_profile(
                    self._cookie(SESSION_COOKIE),
                    self._read_json(),
                    ip=self._client_ip(),
                )
                self._json(HTTPStatus.OK, payload)
                return

            if method == "POST" and path == "/sessions/revoke-others":
                payload = self.auth.revoke_other_sessions(
                    self._cookie(SESSION_COOKIE),
                    ip=self._client_ip(),
                )
                self._json(HTTPStatus.OK, payload)
                return

            session_parts = path.strip("/").split("/")
            if method == "DELETE" and len(session_parts) == 2 and session_parts[0] == "sessions":
                payload = self.auth.revoke_session(
                    self._cookie(SESSION_COOKIE),
                    session_parts[1],
                    ip=self._client_ip(),
                )
                self._json(HTTPStatus.OK, payload)
                return

            if path in {
                "/register",
                "/verify-email",
                "/login",
                "/logout",
                "/password/forgot",
                "/password/reset",
                "/password/change",
                "/resend-verification",
                "/profile",
                "/sessions/revoke-others",
                "/sessions",
                "/guestbook",
                "/backers",
                "/admin/backers",
                "/investment/portfolio",
                "/admin/investment",
                "/admin/investment/transactions",
                "/admin/investment/notification-settings",
                "/messages",
                "/admin/messages",
            } or (len(oauth_parts) == 3 and oauth_parts[0] == "oauth"):
                self._method_not_allowed()
                return

            self._json(HTTPStatus.NOT_FOUND, {"error": "not_found"}, send_body=send_body)
        except AuthError as error:
            if method == "GET" and path.startswith("/oauth/"):
                self._redirect(
                    "/login/?" + urlencode({"oauth_error": error.code}),
                    send_body=send_body,
                )
                return
            self._json(
                HTTPStatus(error.status),
                {"error": error.code, "message": error.message},
                extra_headers=error.headers,
                send_body=send_body,
            )
        except (json.JSONDecodeError, UnicodeDecodeError):
            self._json(
                HTTPStatus.BAD_REQUEST,
                {"error": "invalid_json", "message": "请求内容不是有效 JSON。"},
                send_body=send_body,
            )
        except sqlite3.Error as error:
            print(f"database error: {type(error).__name__}", file=sys.stderr)
            self._json(
                HTTPStatus.SERVICE_UNAVAILABLE,
                {"error": "service_unavailable", "message": "账户服务暂时不可用。"},
                send_body=send_body,
            )
        except Exception as error:  # pragma: no cover - defensive boundary
            print(f"unhandled error: {type(error).__name__}: {error}", file=sys.stderr)
            self._json(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {"error": "internal_error", "message": "账户服务遇到错误。"},
                send_body=send_body,
            )

    def _read_json(self) -> dict[str, Any]:
        content_type = self.headers.get("Content-Type", "").partition(";")[0].strip().lower()
        if content_type != "application/json":
            raise AuthError(415, "unsupported_media_type", "请使用 JSON 请求。")
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError as error:
            raise AuthError(400, "invalid_content_length", "请求长度无效。") from error
        if length <= 0 or length > MAX_JSON_BYTES:
            raise AuthError(413, "request_too_large", "请求内容过大。")
        data = json.loads(self.rfile.read(length).decode("utf-8"))
        if not isinstance(data, dict):
            raise AuthError(400, "invalid_json", "JSON 顶层必须是对象。")
        return data

    def _validate_unsafe_request(self) -> None:
        origin = self.headers.get("Origin", "").rstrip("/")
        if not hmac.compare_digest(origin, self.auth.config.allowed_origin):
            raise AuthError(403, "origin_rejected", "请求来源不受信任。")
        fetch_site = self.headers.get("Sec-Fetch-Site", "")
        if fetch_site == "cross-site":
            raise AuthError(403, "cross_site_rejected", "不允许跨站请求。")
        cookie_token = self._cookie(CSRF_COOKIE) or ""
        header_token = self.headers.get("X-CSRF-Token", "")
        if (
            not cookie_token
            or len(cookie_token) > 256
            or not hmac.compare_digest(cookie_token, header_token)
        ):
            raise AuthError(403, "csrf_rejected", "安全令牌无效，请刷新页面后重试。")

    def _client_ip(self) -> str:
        if self.client_address[0] in {"127.0.0.1", "::1"}:
            return safe_client_ip(self.headers.get("X-Real-IP", ""))
        return safe_client_ip(self.client_address[0])

    def _cookie(self, name: str) -> str | None:
        cookie = SimpleCookie()
        try:
            cookie.load(self.headers.get("Cookie", ""))
        except Exception:
            return None
        morsel = cookie.get(name)
        return morsel.value if morsel is not None else None

    def _csrf_cookie(self, token: str) -> str:
        return f"{CSRF_COOKIE}={token}; Path=/; Secure; HttpOnly; SameSite=Strict; Max-Age=3600"

    def _session_cookie(self, token: str, *, remember: bool) -> str:
        attributes = [
            f"{SESSION_COOKIE}={token}",
            "Path=/",
            "Secure",
            "HttpOnly",
            "SameSite=Lax",
        ]
        if remember:
            attributes.append(f"Max-Age={self.auth.config.remember_seconds}")
        return "; ".join(attributes)

    def _clear_session_cookie(self) -> str:
        return (
            f"{SESSION_COOKIE}=; Path=/; Secure; HttpOnly; SameSite=Lax; "
            "Max-Age=0; Expires=Thu, 01 Jan 1970 00:00:00 GMT"
        )

    def _json(
        self,
        status: HTTPStatus,
        payload: dict[str, Any],
        *,
        send_body: bool = True,
        cookies: list[str] | None = None,
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store, max-age=0")
        self.send_header("Pragma", "no-cache")
        self.send_header("Vary", "Cookie")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        for cookie in cookies or []:
            self.send_header("Set-Cookie", cookie)
        for key, value in (extra_headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if send_body:
            self.wfile.write(body)

    def _redirect(
        self,
        location: str,
        *,
        cookies: list[str] | None = None,
        send_body: bool = True,
    ) -> None:
        body = b"Redirecting"
        self.send_response(HTTPStatus.FOUND)
        self.send_header("Location", location)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store, max-age=0")
        self.send_header("Pragma", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        for cookie in cookies or []:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        if send_body:
            self.wfile.write(body)

    def _method_not_allowed(self) -> None:
        self._json(
            HTTPStatus.METHOD_NOT_ALLOWED,
            {"error": "method_not_allowed"},
            extra_headers={"Allow": "GET, HEAD, POST, PATCH, DELETE"},
        )

    def log_message(self, format_string: str, *args: object) -> None:
        sys.stderr.write(
            "%s - - [%s] %s\n"
            % (self.address_string(), self.log_date_time_string(), format_string % args)
        )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default=LOOPBACK_HOST)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.host != LOOPBACK_HOST:
        print(f"Refusing non-loopback bind address: {args.host}", file=sys.stderr)
        return 2
    if not 1 <= args.port <= 65535:
        print(f"Invalid port: {args.port}", file=sys.stderr)
        return 2
    try:
        auth = AuthService(Config.from_env())
    except Exception as error:
        print(f"Unable to initialize {SERVICE_NAME}: {error}", file=sys.stderr)
        return 2
    server = AuthHTTPServer((args.host, args.port), auth)
    print(f"{SERVICE_NAME} {SERVICE_VERSION} listening on {args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
