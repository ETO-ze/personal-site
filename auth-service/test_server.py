from __future__ import annotations

import json
import tempfile
import threading
import time
import unittest
from http.client import HTTPConnection
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit
from unittest.mock import patch

from auth_core import Config, Mailer, MemoryMailer
from auth_core import AuthService
from oauth_providers import OAuthIdentity
from server import AuthHTTPServer


ORIGIN = "https://duskrain.cn"
GOOD_PASSWORD = "lavender railway window orbit 2026"
NEW_PASSWORD = "copper horizon lantern valley 2027"


class FakeOAuthClient:
    def enabled(self, provider: str) -> bool:
        return provider in {"google", "github"}

    def authorization_url(self, provider: str, *, state: str, challenge: str) -> str:
        return f"https://{provider}.example/authorize?{urlencode({'state': state, 'challenge': challenge})}"

    def exchange_identity(self, provider: str, *, code: str, verifier: str) -> OAuthIdentity:
        if not verifier:
            raise AssertionError("PKCE verifier is required")
        if code == "github-link":
            return OAuthIdentity(
                "github",
                "87695496",
                "rain@example.com",
                True,
                "ETO ze",
                "https://avatars.githubusercontent.com/u/87695496",
            )
        if code == "github-explicit-link":
            return OAuthIdentity(
                "github",
                "87695497",
                "different@example.com",
                True,
                "ETO ze",
                "https://avatars.githubusercontent.com/u/87695497",
            )
        return OAuthIdentity(
            "google",
            "google-subject-1",
            "oauth@example.com",
            True,
            "Night Rain",
            "https://lh3.googleusercontent.com/a/test-avatar",
        )


class AuthHTTPTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        config = Config(
            database_path=Path(self.temporary.name) / "auth.sqlite3",
            secret=b"unit-test-secret-that-is-longer-than-thirty-two-bytes",
            allowed_origin=ORIGIN,
            smtp_mode="log",
            google_client_id="google-client-id",
            google_client_secret="google-client-secret",
            github_client_id="github-client-id",
            github_client_secret="github-client-secret",
            argon_memory_cost=1024,
            argon_time_cost=1,
            argon_parallelism=1,
        )
        self.mailer = MemoryMailer(config)
        self.oauth = FakeOAuthClient()
        self.auth = AuthService(config, mailer=self.mailer, oauth_client=self.oauth)
        self.server = AuthHTTPServer(("127.0.0.1", 0), self.auth)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.cookies: dict[str, str] = {}
        self.csrf = ""

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.temporary.cleanup()

    def request(
        self,
        method: str,
        path: str,
        payload: dict | None = None,
        *,
        secure: bool = True,
    ) -> tuple[int, dict[str, str], dict]:
        headers = {"Accept": "application/json", "User-Agent": "DuskRain-Test/1"}
        body = None
        if self.cookies:
            headers["Cookie"] = "; ".join(f"{key}={value}" for key, value in self.cookies.items())
        if payload is not None:
            body = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if method in {"POST", "PATCH", "DELETE"} and secure:
            headers["Origin"] = ORIGIN
            headers["Sec-Fetch-Site"] = "same-origin"
            headers["X-CSRF-Token"] = self.csrf

        connection = HTTPConnection("127.0.0.1", self.port, timeout=5)
        connection.request(method, path, body=body, headers=headers)
        response = connection.getresponse()
        raw_body = response.read()
        header_pairs = response.getheaders()
        connection.close()

        for name, value in header_pairs:
            if name.lower() != "set-cookie":
                continue
            parsed = SimpleCookie()
            parsed.load(value)
            for key, morsel in parsed.items():
                if morsel["max-age"] == "0" or not morsel.value:
                    self.cookies.pop(key, None)
                else:
                    self.cookies[key] = morsel.value

        try:
            payload_data = json.loads(raw_body) if raw_body else {}
        except json.JSONDecodeError:
            payload_data = {}
        return response.status, dict(header_pairs), payload_data

    def establish_csrf(self) -> None:
        status, _, payload = self.request("GET", "/csrf")
        self.assertEqual(status, 200)
        self.csrf = payload["csrf_token"]
        self.assertEqual(self.cookies["__Host-dr_csrf"], self.csrf)

    def register_and_verify(self) -> None:
        self.establish_csrf()
        status, _, payload = self.request(
            "POST",
            "/register",
            {
                "display_name": "夜雨",
                "email": "rain@example.com",
                "password": GOOD_PASSWORD,
            },
        )
        self.assertEqual(status, 202)
        self.assertTrue(payload["ok"])
        token = self.mailer.messages[-1]["token"]
        status, _, payload = self.request("POST", "/verify-email", {"token": token})
        self.assertEqual(status, 200)
        self.assertTrue(payload["ok"])

        self.assertIn("__Host-dr_session", self.cookies)

    def test_health_config_and_anonymous_session(self) -> None:
        status, headers, payload = self.request("GET", "/healthz")
        self.assertEqual(status, 200)
        self.assertEqual(payload["version"], "2.7.0")
        self.assertIn("no-store", headers["Cache-Control"])

        status, _, payload = self.request("GET", "/config")
        self.assertEqual(status, 200)
        self.assertTrue(payload["registration_available"])
        self.assertEqual(payload["password_min_length"], 15)
        self.assertTrue(payload["oauth_providers"]["google"])
        self.assertTrue(payload["oauth_providers"]["github"])

        status, _, payload = self.request("GET", "/session")
        self.assertEqual(status, 200)
        self.assertFalse(payload["authenticated"])

    def test_real_mailer_batches_recipients_without_exposing_addresses(self) -> None:
        class FakeSMTP:
            instances: list["FakeSMTP"] = []

            def __init__(self, *args, **kwargs) -> None:
                self.sent = []
                self.instances.append(self)

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, traceback) -> None:
                return None

            def login(self, username: str, password: str) -> None:
                self.login_pair = (username, password)

            def send_message(self, message) -> None:
                self.sent.append(message)

        config = Config(
            database_path=Path(self.temporary.name) / "mailer.sqlite3",
            secret=b"unit-test-secret-that-is-longer-than-thirty-two-bytes",
            smtp_mode="smtp",
            smtp_host="smtp.example.com",
            smtp_username="sender@example.com",
            smtp_password="test-only-password",
            smtp_from="sender@example.com",
        )
        mailer = Mailer(config)
        transaction = {
            "id": "11111111-1111-1111-1111-111111111111",
            "transaction_type": "buy",
            "symbol": "NVDA",
            "quantity": "2",
            "unit_price": "100",
            "fee": "0",
            "tax": "0",
            "trade_date": "2026-08-31",
            "trade_time": "18:30",
        }
        with patch("auth_core.smtplib.SMTP_SSL", FakeSMTP):
            result = mailer.send_investment_trade(
                ["first@example.com", "second@example.com"], "股神泽菲特持仓", transaction
            )
        self.assertEqual(result, {"delivered": 2, "failed": 0})
        self.assertEqual(len(FakeSMTP.instances), 1)
        sent = FakeSMTP.instances[0].sent
        self.assertEqual([message["To"] for message in sent], ["first@example.com", "second@example.com"])
        self.assertTrue(all("," not in message["To"] for message in sent))

    def test_unsafe_requests_require_origin_and_csrf(self) -> None:
        status, _, payload = self.request(
            "POST",
            "/login",
            {"email": "rain@example.com", "password": GOOD_PASSWORD},
            secure=False,
        )
        self.assertEqual(status, 403)
        self.assertEqual(payload["error"], "origin_rejected")

        self.establish_csrf()
        self.csrf = "wrong"
        status, _, payload = self.request(
            "POST",
            "/login",
            {"email": "rain@example.com", "password": GOOD_PASSWORD},
        )
        self.assertEqual(status, 403)
        self.assertEqual(payload["error"], "csrf_rejected")

    def test_registration_verification_login_and_logout(self) -> None:
        self.register_and_verify()
        status, _, session = self.request("GET", "/session")
        self.assertEqual(status, 200)
        self.assertTrue(session["authenticated"])
        self.assertEqual(session["user"]["display_name"], "夜雨")
        self.assertEqual(session["user"]["email"], "rain@example.com")

        status, _, _ = self.request("POST", "/logout", {})
        self.assertEqual(status, 200)
        self.assertNotIn("__Host-dr_session", self.cookies)

        status, _, payload = self.request(
            "POST",
            "/login",
            {"email": "rain@example.com", "password": "wrong password value", "remember": False},
        )
        self.assertEqual(status, 401)
        self.assertEqual(payload["error"], "invalid_credentials")

        status, headers, payload = self.request(
            "POST",
            "/login",
            {"email": "rain@example.com", "password": GOOD_PASSWORD, "remember": True},
        )
        self.assertEqual(status, 200)
        self.assertTrue(payload["authenticated"])
        self.assertIn("Max-Age=7776000", headers["Set-Cookie"])

    def test_password_reset_invalidates_old_session(self) -> None:
        self.register_and_verify()
        old_session = self.cookies["__Host-dr_session"]
        status, _, payload = self.request(
            "POST",
            "/password/forgot",
            {"email": "rain@example.com"},
        )
        self.assertEqual(status, 202)
        self.assertTrue(payload["ok"])
        token = self.mailer.messages[-1]["token"]

        status, _, payload = self.request(
            "POST",
            "/password/reset",
            {"token": token, "password": NEW_PASSWORD},
        )
        self.assertEqual(status, 200)
        self.assertTrue(payload["ok"])
        self.assertNotEqual(old_session, self.cookies["__Host-dr_session"])

        self.request("POST", "/logout", {})
        status, _, _ = self.request(
            "POST",
            "/login",
            {"email": "rain@example.com", "password": GOOD_PASSWORD},
        )
        self.assertEqual(status, 401)
        status, _, _ = self.request(
            "POST",
            "/login",
            {"email": "rain@example.com", "password": NEW_PASSWORD},
        )
        self.assertEqual(status, 200)

    def test_profile_password_change_and_session_revoke(self) -> None:
        self.register_and_verify()
        status, _, payload = self.request(
            "PATCH",
            "/profile",
            {
                "display_name": "ETO ze",
                "bio": "Building quiet systems.",
                "location": "Hangzhou",
                "website_url": "https://duskrain.cn/",
            },
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload["display_name"], "ETO ze")
        self.assertEqual(payload["location"], "Hangzhou")

        status, _, sessions = self.request("GET", "/sessions")
        self.assertEqual(status, 200)
        self.assertEqual(len(sessions["sessions"]), 1)
        self.assertTrue(sessions["sessions"][0]["current"])
        self.assertTrue(sessions["sessions"][0]["id"])

        status, _, payload = self.request("POST", "/sessions/revoke-others", {})
        self.assertEqual(status, 200)
        self.assertTrue(payload["ok"])

        status, _, payload = self.request(
            "POST",
            "/password/change",
            {"current_password": GOOD_PASSWORD, "password": NEW_PASSWORD},
        )
        self.assertEqual(status, 200)
        self.assertTrue(payload["ok"])

    def test_device_list_and_individual_revoke(self) -> None:
        self.register_and_verify()
        status, _, _ = self.request(
            "POST",
            "/login",
            {"email": "rain@example.com", "password": GOOD_PASSWORD, "remember": True},
        )
        self.assertEqual(status, 200)
        status, _, payload = self.request("GET", "/sessions")
        self.assertEqual(status, 200)
        other = next(session for session in payload["sessions"] if not session["current"])
        status, _, result = self.request("DELETE", f'/sessions/{other["id"]}', {})
        self.assertEqual(status, 200)
        self.assertTrue(result["ok"])

    def test_explicit_github_connection_keeps_current_account(self) -> None:
        self.register_and_verify()
        status, headers, _ = self.request("GET", "/oauth/github/connect")
        self.assertEqual(status, 302)
        params = parse_qs(urlsplit(headers["Location"]).query)
        callback = "/oauth/github/callback?" + urlencode(
            {"state": params["state"][0], "code": "github-explicit-link"}
        )
        status, headers, _ = self.request("GET", callback)
        self.assertEqual(status, 302)
        self.assertEqual(headers["Location"], "/account/?connection=complete")
        status, _, session = self.request("GET", "/session")
        self.assertEqual(status, 200)
        self.assertEqual(session["user"]["email"], "rain@example.com")
        self.assertIn("github", [item["provider"] for item in session["user"]["connections"]])

    def test_password_policy_and_generic_registration_response(self) -> None:
        self.establish_csrf()
        status, _, payload = self.request(
            "POST",
            "/register",
            {
                "display_name": "Rain",
                "email": "rain@example.com",
                "password": "passwordpassword",
            },
        )
        self.assertEqual(status, 400)
        self.assertEqual(payload["error"], "password_too_common")

        request = {
            "display_name": "Rain",
            "email": "rain@example.com",
            "password": GOOD_PASSWORD,
        }
        first_status, _, first = self.request("POST", "/register", request)
        second_status, _, second = self.request("POST", "/register", request)
        self.assertEqual(first_status, 202)
        self.assertEqual(second_status, 202)
        self.assertEqual(first["message"], second["message"])

        status, _, payload = self.request(
            "POST",
            "/resend-verification",
            {"email": "rain@example.com"},
        )
        self.assertEqual(status, 202)
        self.assertTrue(payload["ok"])
        self.assertEqual(self.mailer.messages[-1]["type"], "verify_email")

    def test_head_and_method_restrictions(self) -> None:
        status, _, payload = self.request("HEAD", "/healthz")
        self.assertEqual(status, 200)
        self.assertEqual(payload, {})
        status, headers, _ = self.request("PUT", "/login", {})
        self.assertEqual(status, 405)
        self.assertIn("GET", headers["Allow"])

    def test_guestbook_requires_login_escapes_by_contract_and_allows_owner_delete(self) -> None:
        self.establish_csrf()
        status, _, payload = self.request(
            "POST",
            "/guestbook",
            {"body": "anonymous"},
        )
        self.assertEqual(status, 401)
        self.assertEqual(payload["error"], "authentication_required")

        self.register_and_verify()
        literal_markup = '<img src=x onerror="alert(1)"> 留言测试'
        status, _, payload = self.request(
            "POST",
            "/guestbook",
            {"body": literal_markup},
        )
        self.assertEqual(status, 201)
        entry = payload["entry"]
        self.assertEqual(entry["body"], literal_markup)
        self.assertTrue(entry["can_delete"])

        status, _, listing = self.request("GET", "/guestbook")
        self.assertEqual(status, 200)
        self.assertEqual(len(listing["entries"]), 1)
        self.assertEqual(listing["entries"][0]["body"], literal_markup)

        status, _, payload = self.request("DELETE", f'/guestbook/{entry["id"]}')
        self.assertEqual(status, 200)
        self.assertTrue(payload["ok"])
        status, _, listing = self.request("GET", "/guestbook")
        self.assertEqual(status, 200)
        self.assertEqual(listing["entries"], [])

    def test_backers_are_public_and_management_requires_owner(self) -> None:
        inserted = self.auth.seed_backers(
            [
                {"display_name": "吕俊泽", "amount": "1208", "currency": "CNY", "display_order": 10},
                {"display_name": "李昕阳", "amount": "50", "currency": "CNY", "display_order": 20},
                {"display_name": "王钰泽", "amount": "9.9", "currency": "CNY", "display_order": 30},
            ]
        )
        self.assertEqual(inserted, 3)
        self.assertEqual(self.auth.seed_backers([]), 0)

        status, _, listing = self.request("GET", "/backers")
        self.assertEqual(status, 200)
        self.assertEqual(
            [item["display_name"] for item in listing["backers"]],
            ["吕俊泽", "李昕阳", "王钰泽"],
        )
        self.assertEqual(listing["backers"][0]["amount"], "1208")
        self.assertEqual(listing["backers"][1]["amount"], "50")
        self.assertEqual(listing["backers"][2]["amount"], "9.9")
        self.assertNotIn("visible", listing["backers"][0])

        self.establish_csrf()
        status, _, payload = self.request(
            "POST",
            "/admin/backers",
            {"display_name": "No owner", "amount": "1", "currency": "USD"},
        )
        self.assertEqual(status, 401)
        self.assertEqual(payload["error"], "authentication_required")

        self.register_and_verify()
        status, _, payload = self.request("GET", "/admin/backers")
        self.assertEqual(status, 403)
        self.assertEqual(payload["error"], "owner_required")

        with self.auth.database.connect() as connection:
            connection.execute("UPDATE users SET role = 'owner' WHERE email = ?", ("rain@example.com",))

        status, _, created = self.request(
            "POST",
            "/admin/backers",
            {
                "display_name": "jack pallorr",
                "amount": "121",
                "currency": "usd",
                "website_url": "https://example.com/",
                "note": "Early supporter",
                "display_order": 5,
                "visible": True,
            },
        )
        self.assertEqual(status, 201)
        backer_id = created["backer"]["id"]
        self.assertEqual(created["backer"]["currency"], "USD")

        status, _, updated = self.request(
            "PATCH",
            f"/admin/backers/{backer_id}",
            {
                "display_name": "jack pallorr",
                "amount": "122.50",
                "currency": "USD",
                "website_url": "",
                "note": "",
                "display_order": 50,
                "visible": False,
            },
        )
        self.assertEqual(status, 200)
        self.assertEqual(updated["backer"]["amount"], "122.5")
        self.assertFalse(updated["backer"]["visible"])

        status, _, listing = self.request("GET", "/backers")
        self.assertEqual(status, 200)
        self.assertNotIn("jack pallorr", [item["display_name"] for item in listing["backers"]])

        status, _, deleted = self.request("DELETE", f"/admin/backers/{backer_id}", {})
        self.assertEqual(status, 200)
        self.assertTrue(deleted["ok"])

    def test_investment_ledger_is_public_owner_managed_and_fifo(self) -> None:
        status, _, public = self.request("GET", "/investment/portfolio")
        self.assertEqual(status, 200)
        self.assertEqual(len(public["accounts"]), 2)
        self.assertEqual(public["summary"]["market_value"], "0.00")

        self.register_and_verify()
        status, _, denied = self.request("GET", "/admin/investment")
        self.assertEqual(status, 403)
        self.assertEqual(denied["error"], "owner_required")
        with self.auth.database.connect() as connection:
            connection.execute("UPDATE users SET role = 'owner' WHERE email = ?", ("rain@example.com",))

        status, _, admin = self.request("GET", "/admin/investment")
        self.assertEqual(status, 200)
        account_id = admin["accounts"][0]["id"]

        status, _, _ = self.request(
            "POST",
            "/admin/investment/transactions",
            {
                "account_id": account_id,
                "transaction_type": "deposit",
                "trade_date": "2026-08-01",
                "amount": "10000",
                "note": "opening cash",
            },
        )
        self.assertEqual(status, 201)
        status, _, _ = self.request(
            "POST",
            "/admin/investment/transactions",
            {
                "account_id": account_id,
                "transaction_type": "withdrawal",
                "trade_date": "2026-08-02",
                "amount": "500",
                "note": "cash transfer",
            },
        )
        self.assertEqual(status, 201)
        status, _, bought = self.request(
            "POST",
            "/admin/investment/transactions",
            {
                "account_id": account_id,
                "transaction_type": "buy",
                "trade_date": "2026-08-02",
                "symbol": "aapl",
                "quantity": "10",
                "unit_price": "100",
                "fee_mode": "auto",
                "tax": "0",
            },
        )
        self.assertEqual(status, 201)
        buy_id = bought["transaction"]["id"]
        self.assertEqual(bought["transaction"]["fee"], "0.00")

        status, _, sold = self.request(
            "POST",
            "/admin/investment/transactions",
            {
                "account_id": account_id,
                "transaction_type": "sell",
                "trade_date": "2026-08-03",
                "symbol": "AAPL",
                "quantity": "4",
                "unit_price": "120",
                "fee_mode": "auto",
                "tax": "0",
            },
        )
        self.assertEqual(status, 201)
        self.assertEqual(sold["transaction"]["fee"], "0.02")
        self.assertEqual(sold["transaction"]["fee_breakdown"], {"sec": "0.01", "finra_taf": "0.01"})

        with self.auth.database.connect() as connection:
            connection.execute(
                "INSERT INTO investment_quote_cache(symbol, price, previous_close, history_json, market_time, fetched_at) "
                "VALUES ('AAPL', '130.0000', '125.0000', '[[1,125],[2,130]]', ?, ?)",
                (int(time.time()), int(time.time())),
            )

        status, _, public = self.request("GET", "/investment/portfolio")
        self.assertEqual(status, 200)
        holding = public["accounts"][0]["holdings"][0]
        self.assertEqual(holding["symbol"], "AAPL")
        self.assertEqual(holding["quantity"], "6.000000")
        self.assertEqual(holding["average_cost"], "100.0000")
        self.assertEqual(holding["market_value"], "780.00")
        self.assertEqual(holding["quote_session"], "regular")
        self.assertEqual(holding["unrealized"], "180.00")
        self.assertEqual(holding["realized"], "79.98")
        self.assertEqual(public["summary"]["investment_profit"], "259.98")
        self.assertEqual(public["summary"]["cash"], "8979.98")
        self.assertEqual(public["summary"]["total_assets"], "9759.98")
        self.assertEqual(public["accounts"][0]["summary"]["cash"], "8979.98")
        self.assertIn("daily_pnl", public)
        self.assertEqual(holding["extended"], {})
        self.assertEqual(len(public["trades"]), 4)
        self.assertEqual(
            {trade["type"] for trade in public["trades"]},
            {"deposit", "withdrawal", "buy", "sell"},
        )
        self.assertEqual(len(public["accounts"][0]["trades"]), 4)
        self.assertEqual(public["accounts"][1]["trades"], [])
        self.assertIn("daily_pnl", public["accounts"][0])

        status, _, admin = self.request("GET", "/admin/investment")
        self.assertEqual(status, 200)
        self.assertEqual(admin["accounts"][0]["cash"], "8979.98")
        self.assertEqual(admin["accounts"][0]["net_contributions"], "9500.00")

        status, _, rejected = self.request(
            "DELETE", f"/admin/investment/transactions/{buy_id}", {}
        )
        self.assertEqual(status, 409)
        self.assertEqual(rejected["error"], "insufficient_position")
        status, _, public = self.request("GET", "/investment/portfolio")
        self.assertEqual(status, 200)
        self.assertEqual(public["accounts"][0]["holdings"][0]["quantity"], "6.000000")

    def test_dividend_defaults_to_ten_percent_tax_with_fractional_cents(self) -> None:
        self.register_and_verify()
        with self.auth.database.connect() as connection:
            connection.execute("UPDATE users SET role = 'owner' WHERE email = ?", ("rain@example.com",))

        status, _, admin = self.request("GET", "/admin/investment")
        self.assertEqual(status, 200)
        account_id = admin["accounts"][1]["id"]
        status, _, created = self.request(
            "POST",
            "/admin/investment/transactions",
            {
                "account_id": account_id,
                "transaction_type": "dividend",
                "trade_date": "2026-06-30",
                "symbol": "TSLL",
                "amount": "0.20976",
                "fee": "0",
                "note": "default withholding tax",
            },
        )
        self.assertEqual(status, 201)
        self.assertEqual(created["transaction"]["amount"], "0.209760")
        self.assertEqual(created["transaction"]["tax"], "0.020976")

        status, _, admin = self.request("GET", "/admin/investment")
        self.assertEqual(status, 200)
        dividend = next(
            item for item in admin["transactions"] if item["transaction_type"] == "dividend"
        )
        self.assertEqual(dividend["amount"], "0.209760")
        self.assertEqual(dividend["tax"], "0.020976")

    def test_trade_email_recipients_and_new_buy_notifications(self) -> None:
        self.register_and_verify()
        with self.auth.database.connect() as connection:
            connection.execute("UPDATE users SET role = 'owner' WHERE email = ?", ("rain@example.com",))
        self.mailer.messages.clear()

        status, _, invalid = self.request(
            "PATCH", "/admin/investment/notification-settings", {"recipients": "not-an-email"}
        )
        self.assertEqual(status, 400)
        self.assertEqual(invalid["error"], "invalid_email")

        status, _, settings = self.request(
            "PATCH",
            "/admin/investment/notification-settings",
            {"recipients": "Owner@Example.com\nsecond@example.com\nowner@example.com"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(
            settings["trade_notification"]["recipients"],
            ["owner@example.com", "second@example.com"],
        )

        status, _, admin = self.request("GET", "/admin/investment")
        self.assertEqual(status, 200)
        self.assertTrue(admin["trade_notification"]["enabled"])
        account = admin["accounts"][1]
        status, _, deposit = self.request(
            "POST",
            "/admin/investment/transactions",
            {"account_id": account["id"], "transaction_type": "deposit", "trade_date": "2026-08-20", "amount": "500"},
        )
        self.assertEqual(status, 201)
        self.assertEqual(deposit["notification"]["status"], "skipped")
        self.assertEqual(self.mailer.messages, [])

        status, _, bought = self.request(
            "POST",
            "/admin/investment/transactions",
            {
                "account_id": account["id"], "transaction_type": "buy", "trade_date": "2026-08-20",
                "symbol": "NVDA", "quantity": "2", "unit_price": "100", "fee_mode": "auto", "tax": "0",
                "send_email": True, "notification_recipients": ["second@example.com"],
            },
        )
        self.assertEqual(status, 201)
        self.assertEqual(bought["notification"]["status"], "sent")
        self.assertEqual(bought["notification"]["recipient_count"], 1)
        self.assertEqual(len(self.mailer.messages), 1)
        self.assertEqual(self.mailer.messages[0]["type"], "investment_trade")
        self.assertEqual(self.mailer.messages[0]["account_name"], account["name"])
        self.assertEqual(self.mailer.messages[0]["recipients"], "second@example.com")

        transaction = bought["transaction"]
        status, _, _ = self.request(
            "PATCH",
            f"/admin/investment/transactions/{transaction['id']}",
            {
                "account_id": account["id"], "transaction_type": "buy", "trade_date": "2026-08-20",
                "symbol": "NVDA", "quantity": "3", "unit_price": "100", "fee_mode": "auto", "tax": "0",
            },
        )
        self.assertEqual(status, 200)
        self.assertEqual(len(self.mailer.messages), 1)

        status, _, silent = self.request(
            "POST",
            "/admin/investment/transactions",
            {
                "account_id": account["id"], "transaction_type": "buy", "trade_date": "2026-08-21",
                "symbol": "AAPL", "quantity": "1", "unit_price": "90", "fee_mode": "auto", "tax": "0",
                "send_email": False, "notification_recipients": ["owner@example.com"],
            },
        )
        self.assertEqual(status, 201)
        self.assertEqual(silent["notification"]["status"], "skipped")
        self.assertEqual(len(self.mailer.messages), 1)

        status, _, unknown = self.request(
            "POST",
            "/admin/investment/transactions",
            {
                "account_id": account["id"], "transaction_type": "buy", "trade_date": "2026-08-22",
                "symbol": "KO", "quantity": "1", "unit_price": "60", "fee_mode": "auto", "tax": "0",
                "send_email": True, "notification_recipients": ["unknown@example.com"],
            },
        )
        self.assertEqual(status, 400)
        self.assertEqual(unknown["error"], "unknown_notification_recipient")

    def test_owner_can_publish_targeted_site_messages_and_members_can_read_them(self) -> None:
        self.register_and_verify()
        status, _, denied = self.request("GET", "/admin/messages")
        self.assertEqual(status, 403)
        with self.auth.database.connect() as connection:
            connection.execute("UPDATE users SET role = 'owner' WHERE email = ?", ("rain@example.com",))
        self.mailer.messages.clear()

        status, _, admin = self.request("GET", "/admin/messages")
        self.assertEqual(status, 200)
        self.assertEqual(len(admin["users"]), 1)
        owner_id = admin["users"][0]["id"]

        status, _, invalid_title = self.request(
            "POST",
            "/admin/messages",
            {
                "title": "无效标题\nBcc: other@example.com",
                "body": "标题不能包含换行。",
                "status": "published",
                "send_email_on_publish": True,
            },
        )
        self.assertEqual(status, 400)
        self.assertEqual(invalid_title["error"], "invalid_site_message_title")

        status, _, invalid_link = self.request(
            "POST",
            "/admin/messages",
            {
                "title": "无效链接",
                "body": "反斜杠不能伪装成站内链接。",
                "link_url": "/\\evil.example/path",
                "status": "draft",
            },
        )
        self.assertEqual(status, 400)
        self.assertEqual(invalid_link["error"], "invalid_site_message_link")

        owner_cookies = dict(self.cookies)
        owner_csrf = self.csrf
        self.cookies = {}
        self.csrf = ""
        self.establish_csrf()
        status, _, _ = self.request(
            "POST",
            "/register",
            {
                "display_name": "旁观会员",
                "email": "observer@example.com",
                "password": GOOD_PASSWORD,
            },
        )
        self.assertEqual(status, 202)
        observer_token = self.mailer.messages[-1]["token"]
        status, _, _ = self.request("POST", "/verify-email", {"token": observer_token})
        self.assertEqual(status, 200)
        observer_cookies = dict(self.cookies)
        observer_csrf = self.csrf
        self.cookies = owner_cookies
        self.csrf = owner_csrf
        self.mailer.messages.clear()

        status, _, draft = self.request(
            "POST",
            "/admin/messages",
            {
                "title": "本周投资记录",
                "body": "新的持仓记录已经更新。\n请登录账户中心查看。",
                "link_url": "/account/investment/",
                "audience": "selected",
                "selected_user_ids": [owner_id],
                "status": "draft",
                "send_email_on_publish": True,
            },
        )
        self.assertEqual(status, 201)
        self.assertEqual(draft["message"]["status"], "draft")
        self.assertEqual(draft["notification"]["status"], "skipped")
        self.assertEqual(self.mailer.messages, [])

        status, _, inbox = self.request("GET", "/messages")
        self.assertEqual(status, 200)
        self.assertEqual(inbox["messages"], [])

        message_id = draft["message"]["id"]
        status, _, published = self.request(
            "PATCH",
            f"/admin/messages/{message_id}",
            {
                "title": "本周投资记录",
                "body": "新的持仓记录已经更新。\n请登录账户中心查看。",
                "link_url": "/account/investment/",
                "audience": "selected",
                "selected_user_ids": [owner_id],
                "status": "published",
                "send_email_on_publish": True,
            },
        )
        self.assertEqual(status, 200)
        self.assertEqual(published["notification"]["status"], "sent")
        self.assertEqual(published["notification"]["recipient_count"], 1)
        self.assertEqual(self.mailer.messages[-1]["type"], "site_message")

        status, _, inbox = self.request("GET", "/messages")
        self.assertEqual(status, 200)
        self.assertEqual(inbox["unread_count"], 1)
        self.assertFalse(inbox["messages"][0]["is_read"])
        self.assertEqual(inbox["messages"][0]["title"], "本周投资记录")
        self.assertNotIn("audience", inbox["messages"][0])
        self.assertNotIn("email_delivery_count", inbox["messages"][0])

        status, _, read = self.request("PATCH", f"/messages/{message_id}/read", {})
        self.assertEqual(status, 200)
        self.assertTrue(read["ok"])
        status, _, inbox = self.request("GET", "/messages")
        self.assertEqual(status, 200)
        self.assertEqual(inbox["unread_count"], 0)
        self.assertTrue(inbox["messages"][0]["is_read"])

        status, _, conflict = self.request(
            "PATCH",
            f"/admin/messages/{message_id}",
            {
                "title": "本周投资记录", "body": "不能退回草稿", "link_url": "",
                "audience": "all", "selected_user_ids": [], "status": "draft",
                "send_email_on_publish": False,
            },
        )
        self.assertEqual(status, 409)
        self.assertEqual(conflict["error"], "published_message_cannot_be_draft")

        self.cookies = observer_cookies
        self.csrf = observer_csrf
        status, _, observer_inbox = self.request("GET", "/messages")
        self.assertEqual(status, 200)
        self.assertEqual(observer_inbox["messages"], [])
        status, _, hidden = self.request("PATCH", f"/messages/{message_id}/read", {})
        self.assertEqual(status, 404)
        self.assertEqual(hidden["error"], "site_message_not_found")

    def test_google_oauth_pkce_login_and_state_replay_rejection(self) -> None:
        status, headers, _ = self.request("GET", "/oauth/google/start?next=%2Faccount%2F")
        self.assertEqual(status, 302)
        authorize = urlsplit(headers["Location"])
        params = parse_qs(authorize.query)
        self.assertEqual(authorize.netloc, "google.example")
        self.assertGreaterEqual(len(params["challenge"][0]), 43)

        callback = "/oauth/google/callback?" + urlencode(
            {"state": params["state"][0], "code": "google-new"}
        )
        status, headers, _ = self.request("GET", callback)
        self.assertEqual(status, 302)
        self.assertEqual(headers["Location"], "/account/")
        self.assertIn("__Host-dr_session", self.cookies)

        status, _, session = self.request("GET", "/session")
        self.assertEqual(status, 200)
        self.assertTrue(session["authenticated"])
        self.assertEqual(session["user"]["email"], "oauth@example.com")
        self.assertEqual(
            session["user"]["avatar_url"],
            "https://lh3.googleusercontent.com/a/test-avatar",
        )

        status, headers, _ = self.request("GET", callback)
        self.assertEqual(status, 302)
        self.assertIn("oauth_error=invalid_oauth_state", headers["Location"])

    def test_github_oauth_links_matching_verified_email(self) -> None:
        self.register_and_verify()
        self.request("POST", "/logout", {})
        status, headers, _ = self.request("GET", "/oauth/github/start")
        self.assertEqual(status, 302)
        params = parse_qs(urlsplit(headers["Location"]).query)
        callback = "/oauth/github/callback?" + urlencode(
            {"state": params["state"][0], "code": "github-link"}
        )
        status, headers, _ = self.request("GET", callback)
        self.assertEqual(status, 302)
        self.assertEqual(headers["Location"], "/account/")
        with self.auth.database.connect() as connection:
            user_count = connection.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            identity = connection.execute(
                "SELECT provider, provider_subject FROM oauth_identities"
            ).fetchone()
        self.assertEqual(user_count, 1)
        self.assertEqual(identity["provider"], "github")
        self.assertEqual(identity["provider_subject"], "87695496")


if __name__ == "__main__":
    unittest.main()
