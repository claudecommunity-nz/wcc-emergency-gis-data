"""Shared fixtures for the wcc_gis test suite.

Two rules govern everything here:

* These are real council servers. Every HTTP response is memoised for the whole
  session (``http_cache``), so a URL is fetched at most once per run no matter
  how many tests want it, and nothing runs in parallel.
* ``gis.niwa.co.nz`` throttles bursts with a spurious 499 "Token Required" and
  403s some user agents. Fetches are retried with a backoff before being
  believed.
"""

from __future__ import annotations

import json
import sys
import time
import urllib.request
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

import wcc_gis  # noqa: E402  (needs the path above)

RETRIES = 3
BACKOFF = 4.0


def pytest_configure(config):
    config.addinivalue_line(
        "markers", "network: test performs live HTTP requests to council servers")


# --------------------------------------------------------------------------
# HTTP: memoise + retry, and count what the SDK asks for
# --------------------------------------------------------------------------

class HttpCache:
    """Wraps ``wcc_gis._fetch``: counts every call, serves repeats from memory.

    ``calls`` records what the SDK *asked* for (including repeats), which is
    what the request-economy test inspects; ``store`` is what actually went out
    on the wire.
    """

    def __init__(self, inner):
        self._inner = inner
        self.store: dict[tuple, object] = {}
        self.calls: list[str] = []

    def __call__(self, url, params=None):
        key = (url, tuple(sorted((params or {}).items())))
        self.calls.append(url)
        if key not in self.store:
            self.store[key] = self._attempt(url, params)
        outcome = self.store[key]
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    def _attempt(self, url, params):
        last = None
        for attempt in range(RETRIES):
            try:
                return self._inner(url, params)
            except wcc_gis.GisError as exc:
                last = exc
                # A 403/429/499 from a throttling host is not a dead endpoint.
                if not any(code in str(exc) for code in ("403", "429", "499", "500", "timed out")):
                    break
                time.sleep(BACKOFF * (attempt + 1))
        return last

    def reset_counter(self):
        self.calls.clear()


@pytest.fixture(scope="module")
def http_cache():
    """Install the memoising wrapper for the requesting module only.

    Module- rather than session-scoped so that sibling suites which mock the
    transport themselves are never quietly served from this cache. Opt in with
    an autouse fixture in the test module (see test_resolution.py).
    """
    inner = wcc_gis._fetch
    cache = HttpCache(inner)
    wcc_gis._fetch = cache
    yield cache
    wcc_gis._fetch = inner


# --------------------------------------------------------------------------
# The static data under test
# --------------------------------------------------------------------------

@pytest.fixture(scope="session")
def catalogue():
    return json.loads((REPO / "catalogue.json").read_text())


@pytest.fixture(scope="session")
def records(catalogue):
    return catalogue["datasets"]


@pytest.fixture(scope="session")
def supplementary():
    return json.loads((REPO / "data" / "sources-supplementary.json").read_text())


@pytest.fixture(scope="session")
def resolved(supplementary):
    return supplementary["resolved"]


@pytest.fixture(scope="session")
def site_catalogue():
    """site/catalogue.json - built by scripts/build_site_data.py, our oracle."""
    payload = json.loads((REPO / "site" / "catalogue.json").read_text())
    return {d["id"]: d for d in payload["datasets"]}


@pytest.fixture(scope="session")
def service_roots(records, resolved):
    """Every distinct ArcGIS service root the SDK could resolve a dataset to.

    Computed exactly the way ``_layer_url`` and build_site_data.py both do it:
    researched endpoint first, spreadsheet URL second, layer id stripped.
    """
    roots = set()
    for record in records:
        fix = (resolved.get(record["id"]) or {}).get("endpoint")
        url = fix or (record["url"] if record.get("link_type") == "arcgis_rest" else None)
        if url and "rest/services" in url:
            url = url.rstrip("/")
            if url.split("/")[-1].isdigit():
                url = url.rsplit("/", 1)[0]
            roots.add(url)
    return sorted(roots)


@pytest.fixture(scope="session")
def service_layers(service_roots):
    """``{service_root: {layer_id: layer_json}}`` - one /layers call per service.

    This is the same request build_site_data.py makes, so it is the ground
    truth both the SDK and the site are checked against. ~29 requests, once.
    """
    out = {}
    for root in service_roots:
        payload = _fetch_layers(root)
        out[root] = {lyr.get("id"): lyr for lyr in (payload.get("layers") or [])}
        time.sleep(0.3)
    return out


def _fetch_layers(root):
    # A browser-ish UA: gis.niwa.co.nz 403s the urllib default.
    headers = {"User-Agent": "Mozilla/5.0 (compatible; wcc-gis-tests/1.0)"}
    last = None
    for attempt in range(RETRIES):
        try:
            request = urllib.request.Request(root + "/layers?f=json", headers=headers)
            with urllib.request.urlopen(request, timeout=45) as response:
                return json.load(response)
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(BACKOFF * (attempt + 1))
    pytest.skip(f"could not read {root}/layers after {RETRIES} tries: {last!r}")
