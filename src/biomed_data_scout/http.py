from __future__ import annotations

import json
import time
from collections.abc import Callable
from pathlib import Path

import httpx

from . import __version__

RETRY = {429, 500, 502, 503, 504}


class Http:
    """A small HTTP client that respects rate limits and retries transient errors."""

    def __init__(self, attempts: int = 3, max_wait: float = 20, transport: httpx.BaseTransport | None = None, cache: Path | None = None):
        self.cache = cache
        self.attempts = attempts
        self.max_wait = max_wait
        self.client = httpx.Client(
            timeout=45,
            follow_redirects=True,
            headers={"User-Agent": f"biomed-data-scout/{__version__}"},
            transport=transport,
        )

    def request(self, method: str, url: str, **kw) -> httpx.Response:
        for attempt in range(self.attempts):
            last = attempt == self.attempts - 1
            try:
                r = self.client.request(method, url, **kw)
            except httpx.TransportError as e:
                # Waiting for timeouts over and over would stall the scan: try once more, then give up.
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

    def cached(self, name: str, load: Callable[[], object], hours: float = 12):
        """For sources that must download their whole catalogue; without a cache folder it downloads every time."""
        if self.cache is None:
            return load()
        path = self.cache / f"{name}.json"
        if path.exists() and time.time() - path.stat().st_mtime < hours * 3600:
            return json.loads(path.read_text(encoding="utf-8"))
        data = load()
        self.cache.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data), encoding="utf-8")
        tmp.replace(path)
        return data

    def get_json(self, url: str, **params):
        return self.request("GET", url, params=params or None).json()

    def post_json(self, url: str, body: dict):
        return self.request("POST", url, json=body).json()
