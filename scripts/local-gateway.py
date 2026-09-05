#!/usr/bin/env python3
"""Loopback-only static server and reverse proxy for local DuskRain work."""

from __future__ import annotations

import argparse
import http.client
import json
import mimetypes
import os
import posixpath
import re
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit


LOOPBACK_HOST = "127.0.0.1"
API_PREFIX = "/api/auth"
LOCAL_COOKIE_NAMES = {
    "__Host-dr_session": "dr_local_session",
    "__Host-dr_csrf": "dr_local_csrf",
}
HOP_BY_HOP_HEADERS = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailer",
    "transfer-encoding",
    "upgrade",
}


class LocalGateway(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(
        self,
        address: tuple[str, int],
        site_root: Path,
        backend_host: str,
        backend_port: int,
    ) -> None:
        super().__init__(address, LocalGatewayHandler)
        self.site_root = site_root.resolve()
        self.backend_host = backend_host
        self.backend_port = backend_port


class LocalGatewayHandler(BaseHTTPRequestHandler):
    server_version = "DuskRainLocal/1.0"
    sys_version = ""
    protocol_version = "HTTP/1.1"

    @property
    def gateway(self) -> LocalGateway:
        return self.server  # type: ignore[return-value]

    def do_GET(self) -> None:  # noqa: N802
        self._dispatch()

    def do_HEAD(self) -> None:  # noqa: N802
        self._dispatch()

    def do_POST(self) -> None:  # noqa: N802
        self._dispatch()

    def do_PATCH(self) -> None:  # noqa: N802
        self._dispatch()

    def do_DELETE(self) -> None:  # noqa: N802
        self._dispatch()

    def do_PUT(self) -> None:  # noqa: N802
        self._dispatch()

    def do_OPTIONS(self) -> None:  # noqa: N802
        self._dispatch()

    def _dispatch(self) -> None:
        path = urlsplit(self.path).path
        if path == "/__local/healthz":
            self._send_json(
                HTTPStatus.OK,
                {
                    "status": "ok",
                    "service": "duskrain-local-gateway",
                    "backend": f"{self.gateway.backend_host}:{self.gateway.backend_port}",
                },
            )
            return
        if path == API_PREFIX or path.startswith(f"{API_PREFIX}/"):
            self._proxy_to_backend()
            return
        self._serve_static()

    def _proxy_to_backend(self) -> None:
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_error(HTTPStatus.BAD_REQUEST, "Invalid Content-Length")
            return
        if content_length < 0 or content_length > 4 * 1024 * 1024:
            self.send_error(HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
            return
        body = self.rfile.read(content_length) if content_length else None

        headers: dict[str, str] = {}
        for name, value in self.headers.items():
            lowered = name.lower()
            if lowered in HOP_BY_HOP_HEADERS or lowered in {"host", "content-length", "cookie"}:
                continue
            headers[name] = value
        incoming_cookie = self.headers.get("Cookie", "")
        if incoming_cookie:
            headers["Cookie"] = _cookies_for_backend(incoming_cookie)
        headers["Host"] = f"{self.gateway.backend_host}:{self.gateway.backend_port}"
        headers["X-Real-IP"] = self.client_address[0]
        if body is not None:
            headers["Content-Length"] = str(len(body))

        connection = http.client.HTTPConnection(
            self.gateway.backend_host,
            self.gateway.backend_port,
            timeout=15,
        )
        try:
            connection.request(self.command, self.path, body=body, headers=headers)
            response = connection.getresponse()
            payload = response.read()
            self.send_response(response.status, response.reason)
            for name, value in response.getheaders():
                lowered = name.lower()
                if lowered in HOP_BY_HOP_HEADERS or lowered == "content-length":
                    continue
                if lowered == "set-cookie":
                    value = _cookie_for_local_http(value)
                self.send_header(name, value)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(payload)
        except (ConnectionError, OSError, http.client.HTTPException):
            self._send_json(
                HTTPStatus.BAD_GATEWAY,
                {"error": "local_backend_unavailable", "message": "本地账户服务尚未就绪。"},
            )
        finally:
            connection.close()

    def _serve_static(self) -> None:
        if self.command not in {"GET", "HEAD"}:
            self.send_error(HTTPStatus.METHOD_NOT_ALLOWED)
            return

        parsed = urlsplit(self.path)
        try:
            request_path = unquote(parsed.path, errors="strict")
        except UnicodeError:
            self.send_error(HTTPStatus.BAD_REQUEST)
            return
        if "\x00" in request_path:
            self.send_error(HTTPStatus.BAD_REQUEST)
            return

        normalized = posixpath.normpath(request_path)
        relative = normalized.lstrip("/")
        candidate = (self.gateway.site_root / Path(relative)).resolve()
        try:
            candidate.relative_to(self.gateway.site_root)
        except ValueError:
            self.send_error(HTTPStatus.FORBIDDEN)
            return

        if candidate.is_dir():
            if not parsed.path.endswith("/"):
                location = f"{parsed.path}/"
                if parsed.query:
                    location += f"?{parsed.query}"
                self.send_response(HTTPStatus.MOVED_PERMANENTLY)
                self.send_header("Location", location)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            candidate /= "index.html"

        if not candidate.is_file():
            self.send_error(HTTPStatus.NOT_FOUND)
            return

        try:
            payload = candidate.read_bytes()
        except OSError:
            self.send_error(HTTPStatus.INTERNAL_SERVER_ERROR)
            return
        content_type = mimetypes.guess_type(candidate.name)[0] or "application/octet-stream"
        if content_type.startswith("text/") or content_type in {
            "application/javascript",
            "application/json",
            "image/svg+xml",
        }:
            content_type = f"{content_type}; charset=utf-8"
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command == "GET":
            self.wfile.write(payload)

    def _send_json(self, status: HTTPStatus, value: dict[str, str]) -> None:
        payload = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(payload)

    def log_message(self, format_string: str, *args: object) -> None:
        print(
            "%s - - [%s] %s"
            % (self.address_string(), self.log_date_time_string(), format_string % args),
            flush=True,
        )


def _cookies_for_backend(raw_cookie: str) -> str:
    mapped: list[str] = []
    reverse_names = {local: backend for backend, local in LOCAL_COOKIE_NAMES.items()}
    for part in raw_cookie.split(";"):
        name, separator, value = part.strip().partition("=")
        if not separator:
            continue
        mapped.append(f"{reverse_names.get(name, name)}={value}")
    return "; ".join(mapped)


def _cookie_for_local_http(raw_cookie: str) -> str:
    result = raw_cookie
    for backend_name, local_name in LOCAL_COOKIE_NAMES.items():
        result = re.sub(
            rf"^{re.escape(backend_name)}=",
            f"{local_name}=",
            result,
            flags=re.IGNORECASE,
        )
    result = re.sub(r";\s*Secure(?=;|$)", "", result, flags=re.IGNORECASE)
    return result


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default=LOOPBACK_HOST)
    parser.add_argument("--port", type=int, default=8787)
    parser.add_argument("--site-root", type=Path, required=True)
    parser.add_argument("--backend-host", default=LOOPBACK_HOST)
    parser.add_argument("--backend-port", type=int, default=9095)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.host != LOOPBACK_HOST or args.backend_host != LOOPBACK_HOST:
        print("Refusing non-loopback address.", flush=True)
        return 2
    if not (1 <= args.port <= 65535 and 1 <= args.backend_port <= 65535):
        print("Invalid port.", flush=True)
        return 2
    site_root = args.site_root.resolve()
    if not site_root.is_dir():
        print(f"Static site root not found: {site_root}", flush=True)
        return 2

    server = LocalGateway(
        (args.host, args.port),
        site_root,
        args.backend_host,
        args.backend_port,
    )
    print(f"DuskRain local gateway listening on http://{args.host}:{args.port}/", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
