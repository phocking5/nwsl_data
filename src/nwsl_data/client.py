"""Small client for the Impect customer API."""

import time
from typing import Any

import requests

TOKEN_URL = "https://login.impect.com/auth/realms/production/protocol/openid-connect/token"
BASE_URL = "https://api.impect.com/v5/customerapi"

# Status codes worth retrying: rate limited, or a temporary server problem
RETRY_STATUSES = {429, 500, 502, 503, 504}


class ImpectError(Exception):
    """Base class for every error this client raises."""


class AccessDenied(ImpectError):
    """403: your account isn't licensed for this resource."""


class NotFound(ImpectError):
    """404: the iteration, match or path doesn't exist."""


class AuthenticationError(ImpectError):
    """Login failed: bad credentials."""


class ImpectClient:
    def __init__(
        self,
        username: str,
        password: str,
        timeout: float = 30,
        max_retries: int = 5,
        min_interval: float = 0.1,
    ) -> None:
        self.username = username
        self.password = password
        self.timeout = timeout
        self.max_retries = max_retries
        self.min_interval = min_interval
        self.session = requests.Session()
        self._last_call = 0.0
        self._token: str | None = None  # fetched lazily by the first get()

    def _authenticate(self) -> None:
        """Log in and attach the access token to every later request."""
        resp = self.session.post(
            TOKEN_URL,
            data={
                "client_id": "api",
                "grant_type": "password",
                "username": self.username,
                "password": self.password,
            },
            timeout=self.timeout,
        )
        if resp.status_code in (400, 401):
            raise AuthenticationError("Login failed: check your Impect username and password")
        resp.raise_for_status()
        self._token = resp.json()["access_token"]
        self.session.headers["Authorization"] = f"Bearer {self._token}"

    def _throttle(self) -> None:
        """Sleep so calls are at least min_interval seconds apart."""
        wait = self.min_interval - (time.monotonic() - self._last_call)
        if wait > 0:
            time.sleep(wait)
        self._last_call = time.monotonic()

    def get(self, path: str, **params: Any) -> Any:
        """GET BASE_URL/path and return the response's "data" payload.

        Logs in on the first call. Retries rate limits, server errors and
        dropped connections with exponential backoff, and logs in again once
        if the token has expired.
        """
        if self._token is None:
            self._authenticate()
        url = f"{BASE_URL}/{path.lstrip('/')}"
        reauthenticated = False

        for attempt in range(self.max_retries + 1):
            self._throttle()
            try:
                resp = self.session.get(url, params=params, timeout=self.timeout)
            except (requests.ConnectionError, requests.Timeout) as exc:
                if attempt == self.max_retries:
                    raise ImpectError(f"GET {path} failed: {exc}") from exc
                time.sleep(2**attempt)
                continue

            if resp.status_code == 401 and not reauthenticated:
                # Token expired (they last 24 hours): log in again and retry
                self._authenticate()
                reauthenticated = True
                continue
            if resp.status_code == 403:
                raise AccessDenied(f"No access to {path}")
            if resp.status_code == 404:
                raise NotFound(f"Not found: {path}")
            if resp.status_code in RETRY_STATUSES and attempt < self.max_retries:
                retry_after = resp.headers.get("Retry-After", "")
                time.sleep(float(retry_after) if retry_after.isdigit() else 2**attempt)
                continue
            if not resp.ok:
                raise ImpectError(f"GET {path} returned {resp.status_code}: {resp.text[:200]}")

            body = resp.json()
            return body["data"] if isinstance(body, dict) and "data" in body else body

        raise ImpectError(f"GET {path} failed after {self.max_retries} retries")

    def iterations(self) -> list[dict]:
        """All iterations (competition seasons) your account can access."""
        return self.get("iterations")

    def matches(self, iteration_id: int) -> list[dict]:
        """All matches in one iteration."""
        return self.get(f"iterations/{iteration_id}/matches")

    def squads(self, iteration_id: int) -> list[dict]:
        """All squads (teams) in one iteration."""
        return self.get(f"iterations/{iteration_id}/squads")

    def events(self, match_id: int) -> list[dict]:
        """All events in one match."""
        return self.get(f"matches/{match_id}/events")
