from __future__ import annotations

import json
import os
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

    def _send(self, method: str, url: str, stream_limit: int | None = None, seconds: float = 60, **kw) -> httpx.Response:
        if stream_limit is None:
            return self.client.request(method, url, **kw)
        with self.client.stream(method, url, **kw) as r:
            data, deadline = bytearray(), time.monotonic() + seconds
            for chunk in r.iter_bytes():
                data += chunk
                if len(data) >= stream_limit or time.monotonic() > deadline:
                    break
        headers = {k: v for k, v in r.headers.items() if k in ("content-range", "retry-after")}
        if "content-encoding" not in r.headers and "content-length" in r.headers:
            headers["x-full-length"] = r.headers["content-length"]
        return httpx.Response(r.status_code, headers=headers, content=bytes(data[:stream_limit]), request=r.request)

    def request(self, method: str, url: str, **kw) -> httpx.Response:
        for attempt in range(self.attempts):
            last = attempt == self.attempts - 1
            try:
                r = self._send(method, url, **kw)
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

    def read_range(self, url: str, first: int, last: int) -> tuple[bytes, int]:
        """Returns bytes first..last and the size of the whole file."""
        r = self.request("GET", url, headers={"Range": f"bytes={first}-{last}"}, stream_limit=last - first + 1)
        if r.status_code != 206 or "/" not in r.headers.get("content-range", ""):
            raise ValueError("The server does not allow reading parts of this file.")
        return r.content, int(r.headers["content-range"].rpartition("/")[2])

    def read_start(self, url: str, limit: int, seconds: float = 40) -> tuple[bytes, bool]:
        """Reads from the start until the limit or the time is up. Returns (content, whether it was cut)."""
        r = self.request("GET", url, headers={"Range": f"bytes=0-{limit - 1}"}, stream_limit=limit + 1, seconds=seconds)
        total = r.headers.get("content-range", "").rpartition("/")[2] or r.headers.get("x-full-length", "")
        cut = len(r.content) < int(total) if total.isdigit() else len(r.content) > limit
        return r.content[:limit], cut

    def cached(self, name: str, load: Callable[[], object], hours: float = 12):
        """For sources that must download their whole catalogue; without a cache folder it downloads every time."""
        if self.cache is None:
            return load()
        path = self.cache / f"{name}.json"
        if path.exists() and time.time() - path.stat().st_mtime < hours * 3600:
            return json.loads(path.read_text(encoding="utf-8"))
        data = load()
        self.cache.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(f".{os.getpid()}.tmp")  # the same file may be fetched by two commands at once
        tmp.write_text(json.dumps(data), encoding="utf-8")
        tmp.replace(path)
        return data

    def get_json(self, url: str, **params):
        return self.request("GET", url, params=params or None).json()

    def post_json(self, url: str, body: dict):
        return self.request("POST", url, json=body).json()
