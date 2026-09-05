from __future__ import annotations

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

if TYPE_CHECKING:
    from auth_core import Config


HTTP_TIMEOUT_SECONDS = 12
MAX_PROVIDER_RESPONSE_BYTES = 1024 * 1024


class OAuthProviderError(Exception):
    """A provider response could not be trusted or completed."""


@dataclass(frozen=True)
class OAuthIdentity:
    provider: str
    subject: str
    email: str
    email_verified: bool
    display_name: str
    avatar_url: str = ""


class OAuthClient:
    def __init__(self, config: "Config") -> None:
        self.config = config

    def enabled(self, provider: str) -> bool:
        if provider == "google":
            return bool(self.config.google_client_id and self.config.google_client_secret)
        if provider == "github":
            return bool(self.config.github_client_id and self.config.github_client_secret)
        return False

    def redirect_uri(self, provider: str) -> str:
        return f"{self.config.base_url}/api/auth/oauth/{provider}/callback"

    def authorization_url(self, provider: str, *, state: str, challenge: str) -> str:
        if not self.enabled(provider):
            raise OAuthProviderError("provider is not configured")
        common = {
            "response_type": "code",
            "redirect_uri": self.redirect_uri(provider),
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        }
        if provider == "google":
            query = {
                **common,
                "client_id": self.config.google_client_id,
                "scope": "openid email profile",
                "prompt": "select_account",
            }
            return f"https://accounts.google.com/o/oauth2/v2/auth?{urlencode(query)}"
        query = {
            **common,
            "client_id": self.config.github_client_id,
            "scope": "read:user user:email",
            "allow_signup": "true",
        }
        return f"https://github.com/login/oauth/authorize?{urlencode(query)}"

    def exchange_identity(self, provider: str, *, code: str, verifier: str) -> OAuthIdentity:
        if provider == "google":
            return self._google_identity(code=code, verifier=verifier)
        if provider == "github":
            return self._github_identity(code=code, verifier=verifier)
        raise OAuthProviderError("unsupported provider")

    def _google_identity(self, *, code: str, verifier: str) -> OAuthIdentity:
        token = self._request_json(
            "https://oauth2.googleapis.com/token",
            method="POST",
            form={
                "client_id": self.config.google_client_id,
                "client_secret": self.config.google_client_secret,
                "code": code,
                "code_verifier": verifier,
                "grant_type": "authorization_code",
                "redirect_uri": self.redirect_uri("google"),
            },
        )
        access_token = token.get("access_token")
        if not isinstance(access_token, str) or not access_token:
            raise OAuthProviderError("Google did not return an access token")
        profile = self._request_json(
            "https://openidconnect.googleapis.com/v1/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        subject = profile.get("sub")
        email = profile.get("email")
        verified = profile.get("email_verified") is True
        name = profile.get("name") or profile.get("given_name") or "Google member"
        avatar_url = profile.get("picture")
        if not isinstance(subject, str) or not subject:
            raise OAuthProviderError("Google identity is missing a stable subject")
        if not isinstance(email, str) or not email or not verified:
            raise OAuthProviderError("Google did not return a verified email")
        return OAuthIdentity(
            "google",
            subject,
            email,
            True,
            str(name),
            str(avatar_url) if isinstance(avatar_url, str) else "",
        )

    def _github_identity(self, *, code: str, verifier: str) -> OAuthIdentity:
        token = self._request_json(
            "https://github.com/login/oauth/access_token",
            method="POST",
            form={
                "client_id": self.config.github_client_id,
                "client_secret": self.config.github_client_secret,
                "code": code,
                "code_verifier": verifier,
                "redirect_uri": self.redirect_uri("github"),
            },
            headers={"Accept": "application/json"},
        )
        access_token = token.get("access_token")
        if not isinstance(access_token, str) or not access_token:
            raise OAuthProviderError("GitHub did not return an access token")
        api_headers = {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {access_token}",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        profile = self._request_json("https://api.github.com/user", headers=api_headers)
        emails = self._request_json("https://api.github.com/user/emails", headers=api_headers)
        subject = profile.get("id")
        if not isinstance(subject, int) or subject <= 0:
            raise OAuthProviderError("GitHub identity is missing a stable id")
        if not isinstance(emails, list):
            raise OAuthProviderError("GitHub did not return an email list")
        verified_emails = [
            item
            for item in emails
            if isinstance(item, dict)
            and item.get("verified") is True
            and isinstance(item.get("email"), str)
            and item.get("email")
        ]
        primary = next((item for item in verified_emails if item.get("primary") is True), None)
        selected = primary or (verified_emails[0] if verified_emails else None)
        if selected is None:
            raise OAuthProviderError("GitHub did not return a verified email")
        name = profile.get("name") or profile.get("login") or "GitHub member"
        avatar_url = profile.get("avatar_url")
        return OAuthIdentity(
            "github",
            str(subject),
            str(selected["email"]),
            True,
            str(name),
            str(avatar_url) if isinstance(avatar_url, str) else "",
        )

    def _request_json(
        self,
        url: str,
        *,
        method: str = "GET",
        form: dict[str, str] | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        request_headers = {
            "Accept": "application/json",
            "User-Agent": "DuskRain-Auth/2.1",
            **(headers or {}),
        }
        body = None
        if form is not None:
            body = urlencode(form).encode("utf-8")
            request_headers["Content-Type"] = "application/x-www-form-urlencoded"
        request = Request(url, data=body, headers=request_headers, method=method)
        try:
            with urlopen(request, timeout=HTTP_TIMEOUT_SECONDS) as response:
                raw = response.read(MAX_PROVIDER_RESPONSE_BYTES + 1)
        except (HTTPError, URLError, TimeoutError) as error:
            raise OAuthProviderError("provider request failed") from error
        if len(raw) > MAX_PROVIDER_RESPONSE_BYTES:
            raise OAuthProviderError("provider response is too large")
        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise OAuthProviderError("provider returned invalid JSON") from error
