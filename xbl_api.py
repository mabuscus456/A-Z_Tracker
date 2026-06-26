"""Lightweight Python wrapper for the OpenXBL API (https://api.xbl.io)."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Any, Mapping
from urllib import error, parse, request


DEFAULT_BASE_URL = "https://api.xbl.io"
DEFAULT_USER_AGENT = "xbl-api-python-wrapper/0.1"


@dataclass
class RateLimitInfo:
    """Rate limit metadata returned by xbl.io response headers."""

    limit: int | None
    spent: int | None
    remaining: int | None


class XblApiError(Exception):
    """Base exception for API failures."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        payload: Any = None,
        rate_limit: RateLimitInfo | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.payload = payload
        self.rate_limit = rate_limit


class XblAuthError(XblApiError):
    """Raised when API authentication fails (HTTP 401)."""


class XblRateLimitError(XblApiError):
    """Raised when the API rate limit is exceeded (HTTP 429)."""


class XblForbiddenError(XblApiError):
    """Raised when the API rejects access (HTTP 403)."""


class XblClient:
    """Client for OpenXBL API.

    By default, this client unwraps the API envelope
    ``{"content": ..., "code": ...}`` and returns ``content``.
    """

    def __init__(
        self,
        api_key: str | None = None,
        *,
        base_url: str = DEFAULT_BASE_URL,
        language: str | None = None,
        timeout: int = 30,
        unwrap_content: bool = True,
        user_agent: str = DEFAULT_USER_AGENT,
    ) -> None:
        self.api_key = api_key or os.getenv("XBL_API_KEY") or os.getenv("X_AUTHORIZATION")
        if not self.api_key:
            raise ValueError(
                "Missing API key. Pass api_key explicitly or set XBL_API_KEY in your environment."
            )

        self.base_url = base_url.rstrip("/")
        self.language = language
        self.timeout = timeout
        self.unwrap_content = unwrap_content
        self.user_agent = user_agent
        self.last_rate_limit: RateLimitInfo | None = None

    def request(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, Any] | None = None,
        json_body: Mapping[str, Any] | None = None,
        headers: Mapping[str, str] | None = None,
        unwrap: bool | None = None,
    ) -> Any:
        """Generic request helper for any endpoint.

        Example:
            client.request("GET", "/v2/account")
        """
        return self._request(
            method=method,
            path=path,
            params=params,
            json_body=json_body,
            headers=headers,
            unwrap=unwrap,
        )

    def account_me(self) -> Any:
        return self._request("GET", "/v2/account")

    def account_by_xuid(self, xuid: str) -> Any:
        return self._request("GET", f"/v2/account/{xuid}")

    def alerts(self, continuation_token: str | None = None) -> Any:
        params = {"continuationToken": continuation_token} if continuation_token else None
        return self._request("GET", "/v2/alerts", params=params)

    def generate_gamertag(
        self,
        *,
        algorithm: int | None = None,
        count: int | None = None,
        locale: str | None = None,
        seed: str | None = None,
    ) -> Any:
        body = {
            "algorithm": algorithm,
            "count": count,
            "locale": locale,
            "seed": seed,
        }
        body = {k: v for k, v in body.items() if v is not None}
        return self._request("POST", "/v2/generate/gamertag", json_body=body)

    def search_gamertag(self, gamertag: str) -> Any:
        return self._request("GET", f"/v2/search/{parse.quote(gamertag)}")

    def friends(self, xuid: str | None = None) -> Any:
        params = {"xuid": xuid} if xuid else None
        return self._request("GET", "/v2/friends", params=params)

    def add_friend(self, xuid: str) -> Any:
        return self._request("PUT", f"/v2/friends/{xuid}")

    def remove_friend(self, xuid: str) -> Any:
        return self._request("DELETE", f"/v2/friends/{xuid}")

    def blocked_friends(self) -> Any:
        return self._request("GET", "/v2/friends/blocked")

    def presence_me(self) -> Any:
        return self._request("GET", "/v2/presence")

    def presence_by_xuid(self, xuid: str) -> Any:
        return self._request("GET", f"/v2/presence/{xuid}")

    def achievements_v2(self) -> Any:
        return self._request("GET", "/v2/achievements")

    def achievements_v3(self) -> Any:
        return self._request("GET", "/v3/achievements")

    def achievements_player_v2(self, xuid: str, title_id: str | None = None) -> Any:
        if title_id:
            return self._request("GET", f"/v2/achievements/player/{xuid}/{title_id}")
        return self._request("GET", f"/v2/achievements/player/{xuid}")

    def achievements_player_v3(self, xuid: str) -> Any:
        return self._request("GET", f"/v3/achievements/player/{xuid}")

    def title_history(self, xuid: str | None = None) -> Any:
        path = f"/v2/titles/{xuid}" if xuid else "/v2/titles"
        return self._request("GET", path)

    def player_summary(self, xuids: str | list[str] | None = None) -> Any:
        if xuids is None:
            return self._request("GET", "/v2/player/summary")

        joined = ",".join(xuids) if isinstance(xuids, list) else xuids
        return self._request("GET", f"/v2/player/summary/{joined}")

    def player_stats(
        self,
        xuids: list[str],
        *,
        groups: list[dict[str, str]] | None = None,
        stats: list[dict[str, str]] | None = None,
    ) -> Any:
        body: dict[str, Any] = {"xuids": xuids}
        if groups is not None:
            body["groups"] = groups
        if stats is not None:
            body["stats"] = stats
        return self._request("POST", "/v2/player/stats", json_body=body)

    def marketplace_search(self, query: str) -> Any:
        return self._request("GET", "/v2/marketplace/search", params={"q": query})

    def marketplace_title(self, title_id: str) -> Any:
        return self._request("GET", f"/v2/marketplace/title/{title_id}")

    def marketplace_new(self) -> Any:
        return self._request("GET", "/v2/marketplace/new")

    def marketplace_top_paid(self) -> Any:
        return self._request("GET", "/v2/marketplace/top-paid")

    def marketplace_top_free(self) -> Any:
        return self._request("GET", "/v2/marketplace/top-free")

    def marketplace_deals(self) -> Any:
        return self._request("GET", "/v2/marketplace/deals")

    def marketplace_best_rated(self) -> Any:
        return self._request("GET", "/v2/marketplace/best-rated")

    def marketplace_coming_soon(self) -> Any:
        return self._request("GET", "/v2/marketplace/coming-soon")

    def marketplace_most_played(self) -> Any:
        return self._request("GET", "/v2/marketplace/most-played")

    def marketplace_store_home(self) -> Any:
        return self._request("GET", "/v2/marketplace/store-home")

    def marketplace_details(self, products: list[str] | str) -> Any:
        if isinstance(products, list):
            products = ",".join(products)
        return self._request("POST", "/v2/marketplace/details", json_body={"products": products})

    def gamepass_all(self) -> Any:
        return self._request("GET", "/v2/gamepass/all")

    def gamepass_pc(self) -> Any:
        return self._request("GET", "/v2/gamepass/pc")

    def gamepass_ea_play(self) -> Any:
        return self._request("GET", "/v2/gamepass/ea-play")

    def gamepass_touch(self) -> Any:
        return self._request("GET", "/v2/gamepass/no-controller")

    def gamepass_new(self) -> Any:
        return self._request("GET", "/v2/gamepass/new")

    def gamepass_coming(self) -> Any:
        return self._request("GET", "/v2/gamepass/coming")

    def gamepass_leaving(self) -> Any:
        return self._request("GET", "/v2/gamepass/leaving")

    def rta_nonce(self) -> Any:
        return self._request("GET", "/v2/rta")

    def rta_chat_auth(self) -> Any:
        return self._request("GET", "/v2/rta/chat")

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, Any] | None = None,
        json_body: Mapping[str, Any] | None = None,
        headers: Mapping[str, str] | None = None,
        unwrap: bool | None = None,
    ) -> Any:
        method = method.upper()
        url = f"{self.base_url}/{path.lstrip('/')}"

        if params:
            clean_params = {k: v for k, v in params.items() if v is not None}
            if clean_params:
                url = f"{url}?{parse.urlencode(clean_params, doseq=True)}"

        req_headers = {
            "X-Authorization": self.api_key,
            "Accept": "application/json",
            "User-Agent": self.user_agent,
        }
        if self.language:
            req_headers["Accept-Language"] = self.language
        if headers:
            req_headers.update(headers)

        data: bytes | None = None
        if json_body is not None:
            data = json.dumps(json_body).encode("utf-8")
            req_headers["Content-Type"] = "application/json"

        req = request.Request(url=url, method=method, headers=req_headers, data=data)

        try:
            with request.urlopen(req, timeout=self.timeout) as response:
                raw = response.read()
                payload = self._decode_payload(raw)
                self.last_rate_limit = self._extract_rate_limit(response.headers)
                return self._unwrap_response(payload, unwrap)
        except error.HTTPError as http_error:
            body_bytes = http_error.read()
            payload = self._decode_payload(body_bytes)
            rate_limit = self._extract_rate_limit(http_error.headers)
            self.last_rate_limit = rate_limit
            self._raise_for_status(http_error.code, payload, rate_limit)
            raise
        except error.URLError as url_error:
            raise XblApiError(f"Network error: {url_error}") from url_error

    def _decode_payload(self, raw: bytes) -> Any:
        if not raw:
            return None

        text = raw.decode("utf-8", errors="replace")
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return text

    def _unwrap_response(self, payload: Any, unwrap: bool | None) -> Any:
        should_unwrap = self.unwrap_content if unwrap is None else unwrap
        if (
            should_unwrap
            and isinstance(payload, dict)
            and "content" in payload
            and "code" in payload
        ):
            return payload["content"]
        return payload

    def _extract_rate_limit(self, headers: Mapping[str, Any] | None) -> RateLimitInfo | None:
        if not headers:
            return None

        def parse_int(name: str) -> int | None:
            value = headers.get(name)
            if value is None:
                return None
            try:
                return int(value)
            except (TypeError, ValueError):
                return None

        limit = parse_int("X-RateLimit-Limit")
        spent = parse_int("X-RateLimit-Spent")
        remaining = parse_int("X-RateLimit-Remaining")

        if limit is None and spent is None and remaining is None:
            return None
        return RateLimitInfo(limit=limit, spent=spent, remaining=remaining)

    def _raise_for_status(
        self,
        status_code: int,
        payload: Any,
        rate_limit: RateLimitInfo | None,
    ) -> None:
        message = self._build_error_message(status_code, payload)

        if status_code == 401:
            raise XblAuthError(
                message,
                status_code=status_code,
                payload=payload,
                rate_limit=rate_limit,
            )
        if status_code == 429:
            raise XblRateLimitError(
                message,
                status_code=status_code,
                payload=payload,
                rate_limit=rate_limit,
            )
        if status_code == 403:
            raise XblForbiddenError(
                message,
                status_code=status_code,
                payload=payload,
                rate_limit=rate_limit,
            )

        raise XblApiError(
            message,
            status_code=status_code,
            payload=payload,
            rate_limit=rate_limit,
        )

    def _build_error_message(self, status_code: int, payload: Any) -> str:
        if isinstance(payload, dict):
            code = payload.get("code")
            message = payload.get("message")

            if "content" in payload and isinstance(payload["content"], dict):
                content = payload["content"]
                code = content.get("code", code)
                message = content.get("message", message)

            if code and message:
                return f"HTTP {status_code} - {code}: {message}"
            if code:
                return f"HTTP {status_code} - {code}"
            if message:
                return f"HTTP {status_code} - {message}"

        if isinstance(payload, str):
            compact = " ".join(payload.split())
            if compact:
                excerpt = compact[:220]
                return f"HTTP {status_code} - {excerpt}"

        return f"HTTP {status_code} - Request failed"
