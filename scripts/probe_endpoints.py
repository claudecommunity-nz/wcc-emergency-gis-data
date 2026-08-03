#!/usr/bin/env python3
"""Probe every endpoint in the catalogue, save each raw response, summarise results.

Reads wcc-em-gis-datasets.json, requests each dataset's URL in parallel, writes
the full response body to samples/<id>.<ext>, and writes a summary keyed by the
same id to probe-results.json.

Kept separate from build_dataset_catalogue.py so re-running the converter never
clobbers probe data, and re-probing never touches the catalogue.

Usage: python3 probe_endpoints.py [--workers N] [--timeout S] [--only PREFIX]
"""

import argparse
import html
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
CATALOGUE = HERE / "catalogue.json"
SAMPLES = HERE / "data" / "samples"
RESULTS = HERE / "data" / "probe-results.json"

UA = "wcc-em-gis-catalogue-check/1.0 (dataset availability check)"
RETRY_ON = (urllib.error.URLError, TimeoutError, ConnectionError)


def probe_url(dataset):
    """An ArcGIS REST endpoint is asked for JSON; anything else is fetched as-is."""
    url = dataset["url"]
    if dataset["link_type"] == "arcgis_rest":
        return url + ("&" if "?" in url else "?") + "f=json"
    return url


def extension_for(content_type, body):
    if "json" in content_type:
        return "json"
    if "html" in content_type:
        return "html"
    if "xml" in content_type:
        return "xml"
    return "json" if body[:1] in (b"{", b"[") else "txt"


def summarise_arcgis(payload):
    """Pull the interesting bits out of an ArcGIS layer/service description."""
    out = {}
    # ArcGIS reports failures as HTTP 200 with an error object in the body.
    if isinstance(payload.get("error"), dict):
        err = payload["error"]
        out["esri_error_code"] = err.get("code")
        out["esri_error"] = err.get("message")
        return out

    for key, field in (("layer_name", "name"), ("layer_type", "type"),
                       ("geometry_type", "geometryType"),
                       ("service_description", "serviceDescription"),
                       ("max_record_count", "maxRecordCount")):
        if payload.get(field) not in (None, ""):
            out[key] = payload[field]

    if isinstance(payload.get("extent"), dict):
        ext = payload["extent"]
        if all(k in ext for k in ("xmin", "ymin", "xmax", "ymax")):
            out["extent"] = [ext["xmin"], ext["ymin"], ext["xmax"], ext["ymax"]]
        sr = ext.get("spatialReference") or {}
        if sr.get("latestWkid") or sr.get("wkid"):
            out["wkid"] = sr.get("latestWkid") or sr.get("wkid")

    if isinstance(payload.get("fields"), list):
        out["field_count"] = len(payload["fields"])
        out["fields"] = [f.get("name") for f in payload["fields"]][:40]
    if isinstance(payload.get("layers"), list):
        out["layer_count"] = len(payload["layers"])
        out["layers"] = [{"id": lyr.get("id"), "name": lyr.get("name")}
                         for lyr in payload["layers"]][:60]
    if payload.get("currentVersion"):
        out["arcgis_version"] = payload["currentVersion"]
    return out


TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.S | re.I)
DESC_RE = re.compile(
    r"<meta[^>]+name=[\"']description[\"'][^>]+content=[\"']([^\"']{0,300})", re.I)


def describe_html(body):
    """Pull <title> and meta description out of a page shell."""
    text = body.decode("utf-8", errors="replace")
    out = {}
    for key, pattern in (("page_title", TITLE_RE), ("page_description", DESC_RE)):
        match = pattern.search(text)
        if match:
            out[key] = " ".join(html.unescape(match.group(1)).split())[:200]
    return out


def get_json(url, timeout):
    request = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read())
    except Exception:
        return None


def verify_portal_item(dataset, result, timeout):
    """An ArcGIS portal page returns 200 even when its item is gone.

    The HTML is a JavaScript shell, so status alone proves nothing. Resolve the
    underlying item through the portal API where the URL lets us, and otherwise
    check the page title actually names the dataset rather than falling back to
    the site's generic landing page.
    """
    url = dataset["url"]
    query = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
    item_id = next((query[k][0] for k in ("webmap", "id", "item") if k in query), None)

    if item_id:
        payload = get_json(
            f"https://www.arcgis.com/sharing/rest/content/items/{item_id}?f=json",
            timeout)
        if payload is None:
            result["item_check"] = "unreachable"
        elif isinstance(payload.get("error"), dict):
            result.update(item_check="not_public", ok=False, status="item_not_public",
                          error=payload["error"].get("message"))
        else:
            result.update(item_check="resolved", item_title=payload.get("title"),
                          item_type=payload.get("type"), item_access=payload.get("access"))
        return

    # No item id in the URL (Hub slug style): fall back to the page title.
    title = (result.get("page_title") or "").lower()
    generic = ("open data" in title or "arcgis" in title
               or "national institute of water" in title)
    if title and generic:
        result.update(item_check="unresolved", ok=False, status="item_unresolved",
                      error=f"Page fell back to a generic site title: "
                            f"{result.get('page_title')!r}")
    elif title:
        result["item_check"] = "title_matches_dataset"


def fetch(dataset, timeout, attempts=2):
    result = {
        "id": dataset["id"],
        "name": dataset["name"],
        "url": dataset["url"],
        "link_type": dataset["link_type"],
    }

    if not dataset["url"]:
        result.update(ok=False, status="no_url", error="No URL in source spreadsheet")
        return result

    probed = probe_url(dataset)
    result["probed_url"] = probed
    request = urllib.request.Request(probed, headers={"User-Agent": UA})

    for attempt in range(1, attempts + 1):
        started = time.monotonic()
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                body = response.read()
                result["http_status"] = response.status
                result["content_type"] = response.headers.get("Content-Type", "")
                result["final_url"] = response.url
                if response.url.rstrip("/") != probed.rstrip("/"):
                    result["redirected"] = True
        except urllib.error.HTTPError as exc:
            body = exc.read()
            result["http_status"] = exc.code
            result["content_type"] = exc.headers.get("Content-Type", "") if exc.headers else ""
            result["error"] = f"HTTP {exc.code} {exc.reason}"
        except RETRY_ON as exc:
            reason = getattr(exc, "reason", exc)
            if attempt < attempts:
                time.sleep(1.5)
                continue
            result.update(ok=False, status="unreachable", error=str(reason),
                          elapsed_ms=round((time.monotonic() - started) * 1000))
            return result

        result["elapsed_ms"] = round((time.monotonic() - started) * 1000)
        result["bytes"] = len(body)
        if attempt > 1:
            result["retried"] = True
        break

    ext = extension_for(result.get("content_type", ""), body)
    sample = SAMPLES / f"{dataset['id']}.{ext}"
    sample.write_bytes(body)
    result["sample_file"] = f"samples/{sample.name}"

    if ext == "json":
        try:
            payload = json.loads(body)
        except json.JSONDecodeError as exc:
            result.update(ok=False, status="bad_json", error=str(exc))
            return result
        if isinstance(payload, dict):
            result.update(summarise_arcgis(payload))

    if ext == "html":
        result.update(describe_html(body))

    if result.get("esri_error"):
        result.update(ok=False, status="esri_error")
    elif result.get("http_status") == 200 and not result.get("error"):
        # A REST endpoint that answers with HTML is a login wall or error page.
        if dataset["link_type"] == "arcgis_rest" and ext != "json":
            result.update(ok=False, status="not_json",
                          error="REST endpoint returned non-JSON")
        else:
            result.update(ok=True, status="ok")
            if dataset["link_type"] == "arcgis_portal":
                verify_portal_item(dataset, result, timeout)
    else:
        result.update(ok=False, status="http_error")

    # A plain web page can only be confirmed as reachable, not as still hosting
    # the dataset - say so rather than implying the link was validated.
    if result.get("ok") and dataset["link_type"] == "web":
        result["verification"] = "reachable_only"
    elif result.get("ok") and dataset["link_type"] == "arcgis_rest":
        result["verification"] = "metadata_confirmed"
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=8,
                        help="concurrent requests (kept modest; these are council servers)")
    parser.add_argument("--timeout", type=float, default=30.0)
    parser.add_argument("--only", help="probe ids starting with this prefix")
    args = parser.parse_args()

    catalogue = json.loads(CATALOGUE.read_text())
    datasets = catalogue["datasets"]
    if args.only:
        datasets = [d for d in datasets if d["id"].startswith(args.only)]

    SAMPLES.mkdir(exist_ok=True)
    started = time.monotonic()
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        results = list(pool.map(lambda d: fetch(d, args.timeout), datasets))
    elapsed = time.monotonic() - started

    by_status = {}
    for r in results:
        by_status[r["status"]] = by_status.get(r["status"], 0) + 1

    RESULTS.write_text(json.dumps({
        "probed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "catalogue": CATALOGUE.name,
        "sample_dir": SAMPLES.name,
        "counts": {"probed": len(results),
                   "ok": sum(1 for r in results if r.get("ok")),
                   "failed": sum(1 for r in results if not r.get("ok"))},
        "by_status": dict(sorted(by_status.items())),
        "elapsed_seconds": round(elapsed, 1),
        "results": results,
    }, indent=2, ensure_ascii=False) + "\n")

    print(f"probed {len(results)} endpoints in {elapsed:.1f}s -> {RESULTS.name}")
    for status, count in sorted(by_status.items()):
        print(f"  {status:<12} {count}")
    for r in results:
        if not r.get("ok"):
            print(f"  ! {r['id']:<30} {r['status']:<12} {str(r.get('error'))[:60]}")


if __name__ == "__main__":
    main()
