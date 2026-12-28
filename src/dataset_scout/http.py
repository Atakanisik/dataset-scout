from __future__ import annotations

import time

import httpx

from . import __version__

RETRY = {429, 500, 502, 503, 504}


class Http:
    """Hız sınırına ve geçici hatalara saygılı, küçük bir HTTP istemcisi."""

    def __init__(self, attempts: int = 3, max_wait: float = 20, transport: httpx.BaseTransport | None = None):
        self.attempts = attempts
        self.max_wait = max_wait
        self.client = httpx.Client(
            timeout=30,
            follow_redirects=True,
            headers={"User-Agent": f"dataset-scout/{__version__}"},
            transport=transport,
        )

    def request(self, method: str, url: str, **kw) -> httpx.Response:
        for attempt in range(self.attempts):
            last = attempt == self.attempts - 1
            try:
                r = self.client.request(method, url, **kw)
            except httpx.TransportError as e:
                # Zaman aşımını tekrar tekrar beklemek taramayı kilitler: bir kez daha dene, sonra bırak.
                if last or (isinstance(e, httpx.TimeoutException) and attempt >= 1):
                    raise
                time.sleep(2**attempt)
                continue
            if r.status_code in RETRY and not last:
                try:
                    wait = float(r.headers.get("retry-after", 2**attempt))
                except ValueError:
                    wait = 2**attempt
                time.sleep(min(wait, self.max_wait))
                continue
            r.raise_for_status()
            return r
        raise AssertionError("unreachable")

    def get_json(self, url: str, **params):
        return self.request("GET", url, params=params or None).json()

    def post_json(self, url: str, body: dict):
        return self.request("POST", url, json=body).json()
