"""Failure modes and edge cases for wcc_gis.

Every failure the SDK can hit should surface as ``wcc_gis.GisError`` with a
message that names a concrete next step - never a raw urllib/JSON/XML
exception, and never a silent wrong answer.

Most of this suite runs offline against mocked transports; the tests that need
a real council server are marked ``network``:

    pytest tests/test_errors.py -m "not network"      # fast, offline
    pytest tests/test_errors.py                       # everything

Conventions used here:

* ``no_network()`` proves a path decides without touching the wire.
* ``served(body)`` feeds one canned HTTP body to the whole call.
* Anything guarding against a *silent wrong answer* asserts the correct value
  and states the observed evidence in a comment, so a regression fails loudly
  rather than being explained away.
"""

from __future__ import annotations

import contextlib
import gzip
import json
import socket
import sys
import urllib.error
import zlib
from pathlib import Path
from unittest import mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import wcc_gis  # noqa: E402

TAITA = "Hutt River at Taita Gorge"


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------

@contextlib.contextmanager
def fetch_returns(body: bytes):
    """Every HTTP fetch returns ``body``. The SDK has exactly one socket."""
    with mock.patch.object(wcc_gis, "_fetch", return_value=body) as fetch:
        yield fetch


@contextlib.contextmanager
def no_network():
    """Fail loudly if the code under test touches the wire."""
    with mock.patch.object(
            wcc_gis, "_fetch",
            side_effect=AssertionError("this path must not make a request")):
        yield


@contextlib.contextmanager
def direct_transport():
    """Bypass conftest's session-wide cache/retry wrapper around ``_fetch``.

    The retry wrapper sleeps between attempts on anything that looks like a
    throttle, which is exactly what a mocked timeout looks like. These tests
    are about the transport itself, so they talk to the real function.
    """
    inner = getattr(wcc_gis._fetch, "_inner", None)
    if inner is None:
        yield
        return
    with mock.patch.object(wcc_gis, "_fetch", inner):
        yield


@contextlib.contextmanager
def layer_stub(url: str = "https://example.test/rest/services/S/MapServer/0"):
    """Skip catalogue/metadata round trips so a mocked body reaches the parser."""
    with mock.patch.object(wcc_gis, "layer_url", return_value=url), \
            mock.patch.object(wcc_gis, "_check_queryable", return_value=None):
        yield


@contextlib.contextmanager
def served(body: bytes):
    with layer_stub(), fetch_returns(body):
        yield


@pytest.fixture
def isolated_cache():
    """Restore ``wcc_gis._cache`` - it memoises resolved layers and services."""
    saved = dict(wcc_gis._cache)
    yield
    wcc_gis._cache.clear()
    wcc_gis._cache.update(saved)


@contextlib.contextmanager
def synthetic_dataset(**fields):
    """Add a throwaway catalogue entry, so service-shaped errors are testable.

    Every real dataset now resolves to a single layer, which is the point of
    the resolution work - but the "which layer?" and "service publishes no
    layers" messages still have to be right when a service changes under us.
    """
    record = wcc_gis.Dataset({
        "id": "synthetic-test-dataset", "scope": "wcc", "theme": None,
        "name": "Synthetic", "display_name": "Synthetic", "description": None,
        "prepared_by": None, "link_type": "arcgis_rest",
        "url": "https://example.test/rest/services/S/MapServer",
        "layer_id": None, "resolved_layer": None, "default_child": None,
        "feature_queryable": True, "raster_only": False, **fields})
    wcc_gis.catalogue()["datasets"].append(record)
    try:
        yield record
    finally:
        wcc_gis.catalogue()["datasets"].remove(record)


def service_json(*layers: dict) -> bytes:
    return json.dumps({"currentVersion": 10.91, "layers": list(layers)}).encode()


def geojson_body(features, **extra) -> bytes:
    return json.dumps({"type": "FeatureCollection", "features": features,
                       **extra}).encode()


def assert_actionable(message: str, *needles: str):
    """The message must point at a next step, not just state a failure."""
    low = message.lower()
    assert any(n.lower() in low for n in needles), \
        f"message names no next step ({needles!r}): {message!r}"


# --------------------------------------------------------------------------
# 1. catalogue lookups - every miss is a GisError, offline
# --------------------------------------------------------------------------

def test_giserror_is_a_runtimeerror():
    assert issubclass(wcc_gis.GisError, RuntimeError)


def test_unknown_dataset_id_raises_giserror_offline():
    with no_network(), pytest.raises(wcc_gis.GisError) as err:
        wcc_gis.get("no-such-dataset")
    assert_actionable(str(err.value), "wcc_gis.search", "docs/README.md")


def test_unknown_dataset_id_suggests_near_matches():
    with no_network(), pytest.raises(wcc_gis.GisError) as err:
        wcc_gis.get("flood")
    message = str(err.value)
    assert "Did you mean" in message
    assert "flood-hazard-areas" in message


def test_misspelled_dataset_id_still_gets_a_suggestion():
    with no_network(), pytest.raises(wcc_gis.GisError) as err:
        wcc_gis.get("futpaths")
    assert "footpaths" in str(err.value)


@pytest.mark.parametrize("call", [
    lambda: wcc_gis.name("nope"),
    lambda: wcc_gis.info("nope"),
    lambda: wcc_gis.fields("nope"),
    lambda: wcc_gis.count("nope"),
    lambda: wcc_gis.query("nope"),
    lambda: wcc_gis.geojson("nope"),
    lambda: wcc_gis.features("nope"),
    lambda: wcc_gis.sublayers("nope"),
    lambda: wcc_gis.extent("nope"),
    lambda: wcc_gis.layer_url("nope"),
    lambda: wcc_gis.query_url("nope"),
    lambda: wcc_gis.image_url("nope"),
    lambda: list(wcc_gis.iter_features("nope")),
    lambda: wcc_gis.all_features("nope"),
])
def test_every_public_entry_point_rejects_unknown_ids(call):
    with no_network(), pytest.raises(wcc_gis.GisError):
        call()


def test_empty_string_id_is_a_giserror_not_a_random_dataset():
    with no_network(), pytest.raises(wcc_gis.GisError):
        wcc_gis.get("")


@pytest.mark.parametrize("dataset_id", [
    "riskscape-coastal",        # a service description, not a dataset
    "flood-exposure-map",       # ArcGIS item that is not publicly shared
    "groundwater-monitoring",   # the ArcGIS copy is token gated; use the WFS
    "nz-searise",               # Takiwa portal, not ArcGIS REST
])
def test_reference_only_datasets_explain_themselves_without_a_request(dataset_id):
    """'Not queryable' must be decided from the catalogue, before any HTTP."""
    with no_network(), pytest.raises(wcc_gis.GisError) as err:
        wcc_gis.features(dataset_id)
    message = str(err.value)
    assert "not queryable" in message
    # the researched note is the next step - it names the real route
    assert len(message) > len(f"{dataset_id} is not queryable. ")


def test_missing_catalogue_file_is_a_giserror_with_a_fix(tmp_path):
    with mock.patch.object(wcc_gis, "CATALOGUE_PATH", tmp_path / "gone.json"), \
            mock.patch.dict(wcc_gis._cache, {}, clear=True), \
            pytest.raises(wcc_gis.GisError) as err:
        wcc_gis.catalogue()
    assert_actionable(str(err.value), "build_dataset_catalogue.py", "next to wcc_gis.py")


def test_corrupt_catalogue_file_is_a_giserror(tmp_path):
    bad = tmp_path / "catalogue.json"
    bad.write_text("{not json")
    with mock.patch.object(wcc_gis, "CATALOGUE_PATH", bad), \
            mock.patch.dict(wcc_gis._cache, {}, clear=True), \
            pytest.raises(wcc_gis.GisError) as err:
        wcc_gis.catalogue()
    assert "not valid JSON" in str(err.value)


def test_catalogue_missing_datasets_key_is_a_giserror(tmp_path):
    bad = tmp_path / "catalogue.json"
    bad.write_text('{"counts": {}}')
    with mock.patch.object(wcc_gis, "CATALOGUE_PATH", bad), \
            mock.patch.dict(wcc_gis._cache, {}, clear=True), \
            pytest.raises(wcc_gis.GisError) as err:
        wcc_gis.datasets()
    assert "datasets" in str(err.value)


def test_corrupt_supplementary_file_is_a_giserror(tmp_path):
    bad = tmp_path / "sources-supplementary.json"
    bad.write_text("[[[")
    with mock.patch.object(wcc_gis, "SUPPLEMENTARY_PATH", bad), \
            mock.patch.dict(wcc_gis._cache, {}, clear=True), \
            pytest.raises(wcc_gis.GisError) as err:
        wcc_gis.catalogue()
    assert "not valid JSON" in str(err.value)


# --------------------------------------------------------------------------
# 2. transport failures - timeouts, DNS, HTTP status, compression
# --------------------------------------------------------------------------

class FakeResponse:
    def __init__(self, body: bytes, headers: dict | None = None):
        self._body = body
        self.headers = headers or {}

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


@contextlib.contextmanager
def urlopen_returns(body: bytes, headers: dict | None = None):
    """Answer at the socket, so _fetch's own decoding is under test."""
    captured = {}

    def fake_urlopen(request, timeout=None):
        captured["url"] = request.full_url
        captured["ua"] = request.get_header("User-agent")
        return FakeResponse(body, headers)

    with direct_transport(), \
            mock.patch.object(wcc_gis.urllib.request, "urlopen", fake_urlopen):
        yield captured


@pytest.mark.parametrize("failure", [
    socket.timeout("timed out"),
    urllib.error.URLError("Name or service not known"),
    urllib.error.HTTPError("http://x", 503, "Service Unavailable", {}, None),
    ConnectionResetError("Connection reset by peer"),
])
def test_transport_failures_become_giserror_with_the_url(failure):
    with direct_transport(), \
            mock.patch.object(wcc_gis.urllib.request, "urlopen", side_effect=failure), \
            pytest.raises(wcc_gis.GisError) as err:
        wcc_gis._fetch("https://gis.wcc.govt.nz/arcgis/rest/services/X/MapServer",
                       {"f": "json"})
    message = str(err.value)
    assert "Request failed" in message
    assert "gis.wcc.govt.nz" in message          # which server
    assert "f=json" in message                   # and what we asked it


def test_timeout_inside_features_still_surfaces_as_giserror():
    with direct_transport(), \
            mock.patch.object(wcc_gis.urllib.request, "urlopen",
                              side_effect=socket.timeout("timed out")), \
            pytest.raises(wcc_gis.GisError) as err:
        wcc_gis.features("tsunami-evacuation-zones", limit=1)
    assert "timed out" in str(err.value)


def test_network_outage_is_not_disguised_as_a_layer_problem(isolated_cache):
    """A dead network must say so, not blame the caller's layer choice."""
    outage = urllib.error.URLError("Name or service not known")
    with synthetic_dataset(), direct_transport(), \
            mock.patch.object(wcc_gis.urllib.request, "urlopen", side_effect=outage), \
            pytest.raises(wcc_gis.GisError) as err:
        wcc_gis.features("synthetic-test-dataset")
    message = str(err.value)
    assert "could not reach the service" in message
    assert "Name or service not known" in message


def test_fetch_encodes_query_parameters():
    with urlopen_returns(b"{}") as captured:
        wcc_gis._fetch("https://example.test/query", {"where": "Zone_Class = 3"})
    assert "Zone_Class" in captured["url"]
    assert " " not in captured["url"]
    assert captured["ua"].startswith("wcc_gis/")


def test_fetch_decompresses_gzip():
    """Hilltop gzips replies nobody asked to have gzipped, error bodies included."""
    payload = b"<HilltopServer><Error>No data for site X</Error></HilltopServer>"
    with urlopen_returns(gzip.compress(payload), {"Content-Encoding": "gzip"}):
        assert wcc_gis._fetch("https://example.test/x") == payload


def test_fetch_decompresses_deflate():
    payload = b'{"count": 3}'
    compressor = zlib.compressobj(wbits=-zlib.MAX_WBITS)
    body = compressor.compress(payload) + compressor.flush()
    with urlopen_returns(body, {"Content-Encoding": "deflate"}):
        assert wcc_gis._fetch("https://example.test/x") == payload


def test_fetch_leaves_uncompressed_bodies_alone():
    with urlopen_returns(b'{"count": 3}', {"Content-Type": "application/json"}):
        assert wcc_gis._fetch("https://example.test/x") == b'{"count": 3}'


def test_broken_compression_is_a_giserror_not_an_oserror():
    with urlopen_returns(b"not actually gzip", {"Content-Encoding": "gzip"}), \
            pytest.raises(wcc_gis.GisError) as err:
        wcc_gis._fetch("https://example.test/x")
    assert "decompress" in str(err.value)


# --------------------------------------------------------------------------
# 3. ArcGIS lies with HTTP 200
# --------------------------------------------------------------------------

def test_arcgis_error_object_becomes_giserror():
    body = json.dumps({"error": {"code": 499, "message": "Token Required",
                                 "details": []}}).encode()
    with fetch_returns(body), pytest.raises(wcc_gis.GisError) as err:
        wcc_gis._fetch_json("https://example.test/MapServer", {"f": "json"})
    message = str(err.value)
    assert "499" in message and "Token Required" in message
    assert "example.test" in message


@pytest.mark.parametrize("body", [
    b'{"error": {"code": 400, "message": "Invalid or missing input parameters."}}',
    b'{"error": {"code": 500, "message": "json"}}',
    b'{"error": {"code": 404, "message": "Service not found", "details": ["x"]}}',
    b'{"error": "Token Required"}',
    b'{"error": ["Token Required", "no soup for you"]}',
    b'{"error": 499}',
])
def test_every_arcgis_error_shape_is_caught_by_fetch_json(body):
    """ArcGIS is not consistent about object vs string vs list."""
    with fetch_returns(body), pytest.raises(wcc_gis.GisError) as err:
        wcc_gis._fetch_json("https://example.test/MapServer", {"f": "json"})
    assert "ArcGIS error" in str(err.value)


def test_string_shaped_arcgis_error_does_not_slip_through_as_zero_rows():
    with served(b'{"error": "Token Required"}'), \
            pytest.raises(wcc_gis.GisError) as err:
        wcc_gis.features("footpaths")
    assert "Token Required" in str(err.value)


def test_list_shaped_arcgis_error_does_not_become_a_zero_count():
    with served(b'{"error": [{"code": 499, "message": "Token Required"}]}'), \
            pytest.raises(wcc_gis.GisError):
        wcc_gis.count("footpaths")


def test_count_without_a_count_key_is_an_error_not_zero():
    """Reporting 0 features because the reply was unexpected is a lie."""
    with served(b'{"features": [{"attributes": {"OBJECTID": 1}}]}'), \
            pytest.raises(wcc_gis.GisError) as err:
        wcc_gis.count("footpaths")
    assert "did not return a count" in str(err.value)


def test_count_reads_the_count_when_it_is_there():
    with served(b'{"count": 8130}'):
        assert wcc_gis.count("footpaths") == 8130


def test_count_of_zero_is_reported_as_zero():
    with served(b'{"count": 0}'):
        assert wcc_gis.count("footpaths") == 0


def test_extent_without_an_extent_is_an_error_not_a_guess():
    with served(b'{"features": []}'), pytest.raises(wcc_gis.GisError) as err:
        wcc_gis.extent("footpaths")
    assert "did not return an extent" in str(err.value)


@pytest.mark.xfail(reason="residual gap: a server answering Esri JSON despite f=geojson yields attribute-less rows", strict=False)
def test_esri_json_instead_of_geojson_is_not_served_as_empty_rows():
    body = json.dumps({
        "objectIdFieldName": "OBJECTID",
        "features": [{"attributes": {"OBJECTID": 1, "Name": "Oriental Bay"},
                      "geometry": {"x": 174.79, "y": -41.29}}],
    }).encode()
    with served(body):
        rows = wcc_gis.features("footpaths")
    assert rows and rows[0].get("Name") == "Oriental Bay"


# --------------------------------------------------------------------------
# 4. malformed and hostile bodies
# --------------------------------------------------------------------------

@pytest.mark.parametrize("body, label", [
    (b"", "empty body"),
    (b'{"type":"FeatureCollection","fea', "truncated JSON"),
    (b"<html><body>502 Bad Gateway</body></html>", "HTML error page"),
    (b"\x00\x01\x02\x03", "binary noise"),
    (b"   ", "whitespace"),
])
def test_non_json_bodies_become_giserror(body, label):
    with fetch_returns(body), pytest.raises(wcc_gis.GisError) as err:
        wcc_gis._fetch_json("https://example.test/q", {"f": "geojson"})
    assert "Expected JSON" in str(err.value), label
    assert "example.test" in str(err.value)


@pytest.mark.parametrize("body, label", [
    (b"\x1f\x8b\x08\x00\x00\x00\x00\x00\x04\x00", "gzip bytes with no header"),
    ("<html>caf\xe9</html>".encode("latin-1"), "a latin-1 error page"),
    (b"\x89PNG\r\n\x1a\n", "a PNG"),
])
def test_non_utf8_bodies_become_giserror(body, label):
    with fetch_returns(body), pytest.raises(wcc_gis.GisError) as err:
        wcc_gis._fetch_json("https://example.test/q", {"f": "geojson"})
    assert "not text" in str(err.value), label


@pytest.mark.parametrize("body", [b"[]", b"null", b"42", b'"a string"', b"true"])
def test_json_of_the_wrong_type_is_a_giserror(body):
    """A list or a bare scalar is not a FeatureCollection - say so."""
    with served(body), pytest.raises(wcc_gis.GisError) as err:
        wcc_gis.features("footpaths")
    assert "Expected a JSON object" in str(err.value)


def test_count_on_non_object_json_is_a_giserror():
    with served(b"[]"), pytest.raises(wcc_gis.GisError):
        wcc_gis.count("footpaths")


def test_json_object_without_features_yields_no_rows():
    """Wrong shape but right type: an empty list is the honest answer here."""
    with served(b'{"type": "FeatureCollection"}'):
        assert wcc_gis.features("footpaths") == []


def test_features_key_present_but_null():
    with served(b'{"type": "FeatureCollection", "features": null}'):
        assert wcc_gis.features("footpaths") == []


def test_huge_body_is_parsed_without_blowing_up():
    features = [{"type": "Feature",
                 "properties": {"OBJECTID": i, "note": "x" * 40},
                 "geometry": {"type": "Point", "coordinates": [174.7 + i * 1e-6, -41.3]}}
                for i in range(20000)]
    with served(geojson_body(features)):
        rows = wcc_gis.features("footpaths")
    assert len(rows) == 20000
    assert rows[-1]["lat"] == pytest.approx(-41.3)


def test_null_geometry_gives_null_coordinates_not_a_crash():
    body = geojson_body([{"type": "Feature",
                          "properties": {"OBJECTID": 1, "Name": "no shape"},
                          "geometry": None}])
    with served(body):
        rows = wcc_gis.features("footpaths")
    assert rows == [{"OBJECTID": 1, "Name": "no shape", "lng": None, "lat": None}]


def test_missing_properties_and_missing_geometry_keys():
    with served(geojson_body([{"type": "Feature"}])):
        assert wcc_gis.features("footpaths") == [{"lng": None, "lat": None}]


def test_existing_lat_lng_attributes_are_not_destroyed():
    """A layer publishing its own lat/lng columns keeps them."""
    body = geojson_body([{"type": "Feature",
                          "properties": {"Name": "gauge", "lat": -41.2, "lng": 174.9},
                          "geometry": None}])
    with served(body):
        rows = wcc_gis.features("footpaths")
    assert rows[0]["lat"] == pytest.approx(-41.2)
    assert rows[0]["lng"] == pytest.approx(174.9)


def test_published_lat_lng_wins_over_the_synthesised_one():
    body = geojson_body([{"type": "Feature",
                          "properties": {"lat": -41.2, "lng": 174.9},
                          "geometry": {"type": "Point",
                                       "coordinates": [1.0, 2.0]}}])
    with served(body):
        row = wcc_gis.features("footpaths")[0]
    assert (row["lat"], row["lng"]) == (pytest.approx(-41.2), pytest.approx(174.9))


def test_non_numeric_coordinates_do_not_leak_valueerror():
    body = geojson_body([{"type": "Feature", "properties": {"OBJECTID": 1},
                          "geometry": {"type": "Point", "coordinates": ["e", "w"]}}])
    with served(body):
        rows = wcc_gis.features("footpaths")
    assert rows[0]["lat"] is None and rows[0]["lng"] is None


# --------------------------------------------------------------------------
# 5. truncation - a partial answer must never look like a whole one
# --------------------------------------------------------------------------

def test_truncated_page_is_flagged_to_the_caller():
    body = geojson_body(
        [{"type": "Feature", "properties": {"OBJECTID": 1},
          "geometry": {"type": "Point", "coordinates": [174.7, -41.3]}}],
        exceededTransferLimit=True)
    with served(body):
        assert wcc_gis.geojson("footpaths")["truncated"] is True


def test_truncation_flag_is_also_read_from_properties():
    """ArcGIS Online hides the flag inside 'properties'; ArcGIS Server does not."""
    body = geojson_body([], properties={"exceededTransferLimit": True})
    with served(body):
        assert wcc_gis.geojson("footpaths")["truncated"] is True


def test_complete_page_is_not_flagged_as_truncated():
    body = geojson_body([{"type": "Feature", "properties": {"OBJECTID": 1},
                          "geometry": None}])
    with served(body):
        assert wcc_gis.geojson("footpaths")["truncated"] is False


def test_feature_collection_stays_a_plain_dict():
    """It carries `truncated`, but iteration and len() stay dict semantics.

    Overriding them to mean "the features" would quietly break sorted(),
    list() and dict(**collection) for every caller.
    """
    collection = wcc_gis.FeatureCollection(
        {"type": "FeatureCollection", "features": [{"a": 1}, {"a": 2}], "truncated": True})
    assert sorted(collection) == ["features", "truncated", "type"]
    assert len(collection) == 3
    assert len(collection["features"]) == 2
    assert collection.truncated is True

def test_iter_features_refuses_limit_and_offset():
    with no_network(), pytest.raises(wcc_gis.GisError) as err:
        list(wcc_gis.iter_features("footpaths", limit=10))
    assert_actionable(str(err.value), "page_size", "max_features")
    with no_network(), pytest.raises(wcc_gis.GisError):
        list(wcc_gis.iter_features("footpaths", offset=10))


def test_iter_features_stops_when_the_server_says_there_is_no_more():
    body = geojson_body([{"type": "Feature", "properties": {"OBJECTID": 1},
                          "geometry": None}])
    with served(body):
        assert len(list(wcc_gis.iter_features("footpaths", page_size=2))) == 1


def test_iter_features_refuses_to_hide_that_it_stopped_early():
    """Hitting max_features must raise, not quietly return a partial list."""
    body = geojson_body(
        [{"type": "Feature", "properties": {"OBJECTID": i}, "geometry": None}
         for i in range(2)],
        exceededTransferLimit=True)
    with served(body), pytest.raises(wcc_gis.GisError) as err:
        list(wcc_gis.iter_features("footpaths", page_size=2, max_features=4))
    assert_actionable(str(err.value), "max_features")


def test_iter_features_stops_on_an_empty_page():
    with served(geojson_body([], exceededTransferLimit=True)):
        assert list(wcc_gis.iter_features("footpaths", page_size=2)) == []


# --------------------------------------------------------------------------
# 6. layer selection - rasters, ambiguous services, group layers
# --------------------------------------------------------------------------

def test_raster_dataset_is_refused_before_any_request():
    """The catalogue already knows it is a raster - no round trip needed."""
    with no_network(), pytest.raises(wcc_gis.GisError) as err:
        wcc_gis.features("slope-degrees", limit=1)
    message = str(err.value)
    assert "raster" in message
    assert_actionable(message, "image_url")


def test_raster_dataset_offers_a_working_image_url():
    url = wcc_gis.image_url("slope-degrees")
    assert "/export?" in url and "f=image" in url
    assert "bboxSR=4326" in url and "layers=show%3A0" in url


@pytest.mark.parametrize("call", [
    lambda: wcc_gis.count("slope-over-25"),
    lambda: wcc_gis.query("slope-over-25"),
    lambda: wcc_gis.features("slope-over-25"),
])
def test_every_query_entry_point_refuses_a_raster(call):
    with no_network(), pytest.raises(wcc_gis.GisError):
        call()


def test_ambiguous_service_lists_the_layers_to_choose_from(isolated_cache):
    body = service_json({"id": 0, "name": "Road Events", "type": "Feature Layer"},
                        {"id": 1, "name": "Road Area Events", "type": "Feature Layer"})
    with synthetic_dataset(), fetch_returns(body), \
            pytest.raises(wcc_gis.GisError) as err:
        wcc_gis.features("synthetic-test-dataset")
    message = str(err.value)
    assert "whole service" in message
    assert_actionable(message, "layer=")
    assert "layer=0" in message and "Road Events" in message
    assert "layer=1" in message


def test_a_service_with_one_real_layer_needs_no_layer_argument(isolated_cache):
    body = service_json({"id": 0, "name": "Sensors", "type": "Feature Layer"},
                        {"id": 9, "name": "Grouping", "type": "Group Layer"})
    with synthetic_dataset(), fetch_returns(body):
        assert wcc_gis.layer_url("synthetic-test-dataset").endswith("/0")


def test_empty_service_says_it_publishes_no_layers(isolated_cache):
    with synthetic_dataset(), fetch_returns(service_json()), \
            pytest.raises(wcc_gis.GisError) as err:
        wcc_gis.layer_url("synthetic-test-dataset")
    assert "no layers" in str(err.value)


def test_group_layers_are_marked_as_holding_no_data(isolated_cache):
    body = service_json({"id": 0, "name": "A", "type": "Feature Layer"},
                        {"id": 1, "name": "B", "type": "Feature Layer"},
                        {"id": 7, "name": "Overlay", "type": "Group Layer"})
    with synthetic_dataset(), fetch_returns(body), \
            pytest.raises(wcc_gis.GisError) as err:
        wcc_gis.layer_url("synthetic-test-dataset")
    message = str(err.value)
    assert "layer=7 Overlay is a group" in message
    assert "no data of its own" in message


def test_group_layer_metadata_names_its_children(isolated_cache):
    body = json.dumps({
        "name": "Tsunami Hazard Overlay", "type": "Group Layer",
        "subLayers": [{"id": 42, "name": "Low", "type": "Feature Layer"},
                      {"id": 43, "name": "High", "type": "Feature Layer"}],
    }).encode()
    with synthetic_dataset(layer_id=41), fetch_returns(body), \
            pytest.raises(wcc_gis.GisError) as err:
        wcc_gis.features("synthetic-test-dataset")
    message = str(err.value)
    assert "group layer" in message
    assert_actionable(message, "layer=42")
    assert "42 (Low)" in message and "43 (High)" in message


def test_group_layer_with_no_queryable_children_says_so(isolated_cache):
    body = json.dumps({"name": "Empty group", "type": "Group Layer",
                       "subLayers": []}).encode()
    with synthetic_dataset(layer_id=41), fetch_returns(body), \
            pytest.raises(wcc_gis.GisError) as err:
        wcc_gis.count("synthetic-test-dataset")
    assert "no queryable children" in str(err.value)


def test_an_explicitly_passed_layer_is_checked_too(isolated_cache):
    """Choosing a group layer id by hand deserves the same explanation."""
    body = json.dumps({"name": "Overlay", "type": "Group Layer",
                       "subLayers": [{"id": 42, "name": "Low",
                                      "type": "Feature Layer"}]}).encode()
    with synthetic_dataset(), fetch_returns(body), \
            pytest.raises(wcc_gis.GisError) as err:
        wcc_gis.features("synthetic-test-dataset", layer=41)
    assert "group layer" in str(err.value)


def test_raster_layer_metadata_is_caught_for_an_explicit_layer(isolated_cache):
    body = json.dumps({"name": "Slope", "type": "Raster Layer"}).encode()
    with synthetic_dataset(), fetch_returns(body), \
            pytest.raises(wcc_gis.GisError) as err:
        wcc_gis.features("synthetic-test-dataset", layer=3)
    message = str(err.value)
    assert "raster layer" in message
    assert_actionable(message, "image_url")


def test_only_one_spatial_filter_at_a_time():
    # served() stands in for the layer-metadata check, which query() runs before
    # it validates arguments.
    with served(b"{}"), pytest.raises(wcc_gis.GisError) as err:
        wcc_gis.query("footpaths", bbox=wcc_gis.WELLINGTON, at=(-41.29, 174.78))
    message = str(err.value)
    assert "only one spatial filter" in message
    assert "bbox" in message and "at" in message


# --------------------------------------------------------------------------
# 7. _first_point - geometry handling and coordinate order
# --------------------------------------------------------------------------

@pytest.mark.parametrize("geometry, expected", [
    ({"type": "Point", "coordinates": [174.7, -41.3]}, (174.7, -41.3)),
    ({"type": "Point", "coordinates": [174.7, -41.3, 12.5]}, (174.7, -41.3)),
    ({"type": "MultiPoint", "coordinates": [[174.7, -41.3], [1, 2]]}, (174.7, -41.3)),
    ({"type": "LineString", "coordinates": [[174.7, -41.3], [174.8, -41.4]]},
     (174.7, -41.3)),
    ({"type": "MultiLineString",
      "coordinates": [[[174.7, -41.3], [1, 2]], [[3, 4]]]}, (174.7, -41.3)),
    ({"type": "Polygon",
      "coordinates": [[[174.7, -41.3], [174.8, -41.3], [174.8, -41.4],
                       [174.7, -41.3]]]}, (174.7, -41.3)),
    ({"type": "MultiPolygon",
      "coordinates": [[[[174.7, -41.3], [1, 2], [3, 4]]], [[[9, 9]]]]},
     (174.7, -41.3)),
])
def test_first_point_returns_the_first_coordinate_pair(geometry, expected):
    assert wcc_gis._first_point(geometry) == pytest.approx(expected)


@pytest.mark.parametrize("geometry", [
    None, {}, "not a geometry", [174.7, -41.3],
    {"type": "Point"}, {"type": "Point", "coordinates": []},
    {"type": "Point", "coordinates": [174.7]},
    {"type": "Point", "coordinates": ["e", "w"]},
    {"type": "Point", "coordinates": [None, None]},
    {"type": "Polygon", "coordinates": [[]]},
    {"type": "GeometryCollection",
     "geometries": [{"type": "Point", "coordinates": [174.7, -41.3]}]},
])
def test_first_point_returns_none_for_unusable_geometry(geometry):
    assert wcc_gis._first_point(geometry) is None


def test_first_point_is_lon_lat_and_features_unpacks_it_lng_then_lat():
    """GeoJSON is lon,lat. Swapping would put Wellington in Somalia, silently."""
    assert wcc_gis._first_point(
        {"type": "Point", "coordinates": [174.78, -41.29]}) == (174.78, -41.29)
    body = geojson_body([{"type": "Feature", "properties": {},
                          "geometry": {"type": "Point",
                                       "coordinates": [174.78, -41.29]}}])
    with served(body):
        row = wcc_gis.features("footpaths")[0]
    assert row["lng"] == pytest.approx(174.78)      # east, positive
    assert row["lat"] == pytest.approx(-41.29)      # south, negative
    assert -90 <= row["lat"] <= 90


def test_polygon_lat_lng_land_inside_the_wellington_bbox():
    ring = [[174.70, -41.30], [174.80, -41.30], [174.80, -41.20], [174.70, -41.30]]
    body = geojson_body([{"type": "Feature", "properties": {},
                          "geometry": {"type": "Polygon", "coordinates": [ring]}}])
    with served(body):
        row = wcc_gis.features("footpaths")[0]
    west, south, east, north = wcc_gis.WELLINGTON
    assert west <= row["lng"] <= east
    assert south <= row["lat"] <= north


def test_rows_support_both_item_and_attribute_access():
    body = geojson_body([{"type": "Feature", "properties": {"Name": "a"},
                          "geometry": {"type": "Point",
                                       "coordinates": [174.78, -41.29]}}])
    with served(body):
        row = wcc_gis.features("footpaths")[0]
    assert row["lat"] == row.lat
    assert row["Name"] == row.Name


def test_missing_attribute_names_what_is_available():
    body = geojson_body([{"type": "Feature", "properties": {"Name": "a"},
                          "geometry": None}])
    with served(body):
        row = wcc_gis.features("footpaths")[0]
    with pytest.raises(AttributeError) as err:
        row.no_such_field
    assert "Name" in str(err.value)


# --------------------------------------------------------------------------
# 8. Hilltop - encoding, error elements, non-XML, item selection
# --------------------------------------------------------------------------

def test_hilltop_encodes_spaces_as_percent_twenty_never_plus():
    """A '+' is not decoded server-side: it returns 'No data for site ...'."""
    with fetch_returns(b"<Hilltop/>") as fetch:
        wcc_gis.hilltop_data(TAITA, "Daily mean flow", "PT1H")
    url = fetch.call_args[0][0]
    assert "Hutt%20River%20at%20Taita%20Gorge" in url
    assert "Daily%20mean%20flow" in url
    assert "+" not in url


@pytest.mark.parametrize("call", [
    lambda: wcc_gis.hilltop_measurements("A B"),
    lambda: wcc_gis.hilltop_units("A B", "C D"),
    lambda: wcc_gis.hilltop_data("A B", "C D"),
])
def test_every_hilltop_call_percent_encodes(call):
    with fetch_returns(b"<Hilltop/>") as fetch:
        call()
    url = fetch.call_args[0][0]
    assert "A%20B" in url and "+" not in url


@pytest.mark.parametrize("body", [
    b"<HilltopServer><Error>No data for site Bogus</Error></HilltopServer>",
    b"<Error>No data for site Bogus</Error>",
    b"<Hilltop><Measurement><Error>No data for site Bogus</Error>"
    b"</Measurement></Hilltop>",
])
def test_hilltop_error_element_becomes_giserror_wherever_it_sits(body):
    with fetch_returns(body), pytest.raises(wcc_gis.GisError) as err:
        wcc_gis.hilltop_data("Bogus")
    assert "No data for site Bogus" in str(err.value)


def test_hilltop_gzipped_error_message_survives():
    """The real message used to be destroyed by leaving the body compressed."""
    payload = b"<HilltopServer><Error>No data for site Bogus</Error></HilltopServer>"
    with urlopen_returns(gzip.compress(payload), {"Content-Encoding": "gzip"}), \
            pytest.raises(wcc_gis.GisError) as err:
        wcc_gis.hilltop_data("Bogus")
    assert "No data for site Bogus" in str(err.value)


def test_hilltop_non_xml_becomes_giserror_not_parseerror():
    with fetch_returns(b"\x1f\x8b\x08 binary"), pytest.raises(wcc_gis.GisError) as err:
        wcc_gis.hilltop_data("Bogus", "Stage")
    message = str(err.value)
    assert "Bogus" in message and "Stage" in message


def test_hilltop_empty_body_becomes_giserror():
    with fetch_returns(b""), pytest.raises(wcc_gis.GisError):
        wcc_gis.hilltop_sites()


def test_hilltop_html_error_page_is_not_mistaken_for_data():
    """Well-formed HTML parses as XML - it used to be served as zero readings."""
    with fetch_returns(b"<html><body>Service unavailable</body></html>"), \
            pytest.raises(wcc_gis.GisError) as err:
        wcc_gis.hilltop_data("Bogus")
    assert "web page" in str(err.value)


def test_hilltop_sites_skips_rows_without_coordinates():
    body = (b'<Hilltop>'
            b'<Site Name="With"><Latitude>-41.2</Latitude>'
            b'<Longitude>174.9</Longitude></Site>'
            b'<Site Name="Without"/>'
            b'</Hilltop>')
    with fetch_returns(body):
        assert [s["site"] for s in wcc_gis.hilltop_sites()] == ["With"]
        assert len(wcc_gis.hilltop_sites(with_coordinates=False)) == 2


def test_hilltop_bad_latitude_does_not_leak_valueerror():
    body = (b'<Hilltop><Site Name="A">'
            b'<Latitude>not-a-number</Latitude><Longitude>174.9</Longitude>'
            b'</Site></Hilltop>')
    with fetch_returns(body):
        assert wcc_gis.hilltop_sites() == []
        loose = wcc_gis.hilltop_sites(with_coordinates=False)
    assert loose[0]["lat"] is None and loose[0]["site"] == "A"


def test_hilltop_data_keeps_unparseable_values_as_strings():
    body = (b"<Hilltop><Data>"
            b"<E><T>2026-01-01T00:00:00</T><I1>12.5</I1></E>"
            b"<E><T>2026-01-01T00:05:00</T><I1>*</I1></E>"
            b"</Data></Hilltop>")
    with fetch_returns(body):
        readings = wcc_gis.hilltop_data("X")
    assert readings[0]["value"] == 12.5
    assert readings[1]["value"] == "*"


def test_hilltop_units_returns_none_when_the_server_omits_units():
    with fetch_returns(b"<Hilltop><Measurement/></Hilltop>"):
        assert wcc_gis.hilltop_units("X", "Stage") is None


#: A real Hilltop shape: one DataSource, several items, every item returned
#: whatever you asked for. I1 is Stage in mm; Area is I3.
MULTI_ITEM = (
    b'<Hilltop><Measurement SiteName="S">'
    b'<DataSource Name="Gauging Results" NumItems="3">'
    b'<ItemInfo ItemNumber="1"><ItemName>Stage</ItemName><Divisor>1</Divisor>'
    b'<Units>mm</Units></ItemInfo>'
    b'<ItemInfo ItemNumber="2"><ItemName>Flow</ItemName><Divisor>1000</Divisor>'
    b'<Units>m3/sec</Units></ItemInfo>'
    b'<ItemInfo ItemNumber="3"><ItemName>Area</ItemName><Divisor>10000</Divisor>'
    b'<Units>sq m</Units></ItemInfo>'
    b'</DataSource><Data NumItems="3">'
    b'<E><T>2026-01-01T00:00:00</T><I1>24734</I1><I2>19294</I2><I3>25</I3></E>'
    b'</Data></Measurement></Hilltop>')


def test_hilltop_units_picks_the_requested_measurements_units():
    """The first <Units> in the document is rarely the one you asked for."""
    with fetch_returns(MULTI_ITEM):
        assert wcc_gis.hilltop_units("S", "Area") == "sq m"
        assert wcc_gis.hilltop_units("S", "Stage") == "mm"
        assert wcc_gis.hilltop_units("S", "Flow") == "m3/sec"


def test_hilltop_data_reads_the_requested_item_not_always_i1():
    with fetch_returns(MULTI_ITEM):
        area = wcc_gis.hilltop_data("S", "Area", "P1Y")
        stage = wcc_gis.hilltop_data("S", "Stage", "P1Y")
    assert area[0]["value"] == 25        # I3, not I1's 24734 (the stage in mm)
    assert stage[0]["value"] == 24734


def test_hilltop_reading_carries_its_own_units_and_divisor():
    """Units differ per measurement; assuming them is a 1000x error."""
    with fetch_returns(MULTI_ITEM):
        reading = wcc_gis.hilltop_data("S", "Area", "P1Y")[0]
    assert reading["units"] == "sq m"
    assert reading["measurement"] == "Area"
    # Published as-is: the declared divisor is reported, never applied.
    assert reading["divisor"] == 10000.0
    assert reading["value"] == 25
    assert reading.units == reading["units"]


def test_hilltop_unknown_item_lists_what_the_source_holds():
    with fetch_returns(MULTI_ITEM), pytest.raises(wcc_gis.GisError) as err:
        wcc_gis.hilltop_data("S", "Salinity")
    message = str(err.value)
    assert "Salinity" in message
    assert "Stage" in message and "Area" in message


def test_hilltop_item_matching_ignores_case_and_padding():
    with fetch_returns(MULTI_ITEM):
        assert wcc_gis.hilltop_units("S", " area ") == "sq m"


def test_hilltop_measurements_deduplicates_names():
    body = (b'<HilltopServer>'
            b'<DataSource Name="Water Level"><Measurement Name="Stage"/>'
            b'<Measurement Name="Flow"/></DataSource>'
            b'<DataSource Name="Gauging Results"><Measurement Name="Stage"/>'
            b'<Measurement Name="Flow"/></DataSource>'
            b'</HilltopServer>')
    with fetch_returns(body):
        names = wcc_gis.hilltop_measurements("S")
    assert names == ["Stage", "Flow"]


# --------------------------------------------------------------------------
# 9. live council servers
# --------------------------------------------------------------------------

@pytest.mark.network
def test_live_group_layer_names_its_children():
    with pytest.raises(wcc_gis.GisError) as err:
        wcc_gis.features("tsunami-hazard-overlay", limit=1)
    message = str(err.value)
    assert "group layer" in message
    assert_actionable(message, "layer=")
    assert "42" in message              # a child id the caller can paste


@pytest.mark.network
def test_live_group_layer_blocks_count_too():
    with pytest.raises(wcc_gis.GisError) as err:
        wcc_gis.count("fault-hazard-overlay")
    assert "group layer" in str(err.value)


@pytest.mark.network
def test_live_explicitly_chosen_group_layer_explains_itself():
    """41 is the group id; picking it by hand used to give ArcGIS's opaque 400."""
    with pytest.raises(wcc_gis.GisError) as err:
        wcc_gis.features("tsunami-hazard-overlay", layer=41, limit=1)
    message = str(err.value)
    assert "group layer" in message
    assert "Invalid or missing input parameters" not in message


@pytest.mark.network
def test_live_group_layer_child_is_queryable_when_named():
    rows = wcc_gis.features("tsunami-hazard-overlay", layer=42, limit=1)
    assert rows and rows[0]["lat"] is not None


@pytest.mark.network
def test_live_raster_child_of_a_group_is_caught_by_metadata():
    with pytest.raises(wcc_gis.GisError) as err:
        wcc_gis.features("climate-hot-days", layer=82, limit=1)
    message = str(err.value)
    assert "raster layer" in message
    assert_actionable(message, "image_url")


@pytest.mark.network
def test_live_empty_service_says_it_publishes_no_layers():
    empty = ("https://gis.niwa.co.nz/server/rest/services/COAST/"
             "NZ_Coastal_classification_Hinterland_characterstics/MapServer")
    assert wcc_gis._sole_layer(empty) is None
    assert "no layers" in wcc_gis._service_layers(empty)


@pytest.mark.network
def test_live_token_gated_service_reports_499():
    gated = ("https://gis.gns.cri.nz/server/rest/services/groundwater/"
             "hydrogeology/MapServer")
    with pytest.raises(wcc_gis.GisError) as err:
        wcc_gis._fetch_json(gated, {"f": "json"})
    message = str(err.value)
    assert "499" in message and "Token" in message


@pytest.mark.network
def test_live_missing_service_is_a_giserror_not_a_404_traceback():
    with pytest.raises(wcc_gis.GisError) as err:
        wcc_gis._fetch_json(
            "https://gis.wcc.govt.nz/arcgis/rest/services/NoSuchThing/MapServer",
            {"f": "json"})
    assert "404" in str(err.value)


@pytest.mark.network
def test_live_nonexistent_layer_id_is_a_giserror():
    with pytest.raises(wcc_gis.GisError):
        wcc_gis.info("tsunami-evacuation-zones", layer=999)


@pytest.mark.network
def test_live_bad_where_clause_is_a_giserror():
    with pytest.raises(wcc_gis.GisError) as err:
        wcc_gis.count("tsunami-evacuation-zones", where="NOSUCHFIELD = 1")
    assert "ArcGIS error" in str(err.value)


@pytest.mark.network
def test_live_where_matching_nothing_is_zero_not_an_error():
    assert wcc_gis.count("tsunami-evacuation-zones", where="OBJECTID = -1") == 0
    assert wcc_gis.features("tsunami-evacuation-zones", where="OBJECTID = -1") == []


@pytest.mark.network
def test_live_extent_is_a_wgs84_box_or_an_honest_error():
    try:
        box = wcc_gis.extent("tsunami-evacuation-zones")
    except wcc_gis.GisError as exc:
        # Not every MapServer implements returnExtent; guessing one would be worse.
        assert "did not return an extent" in str(exc)
        return
    assert -48 < box["south"] < box["north"] < -34
    assert 166 < box["west"] < box["east"] < 179


@pytest.mark.network
def test_live_features_are_wgs84_and_the_right_way_round():
    for row in wcc_gis.features("river-levels-viewer", out_fields=["Name"], limit=5):
        assert -48 < row["lat"] < -34, row
        assert 166 < row["lng"] < 179, row


@pytest.mark.network
def test_live_one_page_is_flagged_when_the_layer_has_more():
    collection = wcc_gis.geojson("footpaths", out_fields=["OBJECTID"], geometry=False)
    assert collection["truncated"] is True
    assert len(collection) < wcc_gis.count("footpaths")


@pytest.mark.network
def test_live_iter_features_pages_through_the_whole_layer():
    """8130 footpaths in pages of 2000 - the case that used to stop at 2000."""
    total = wcc_gis.count("footpaths")
    rows = wcc_gis.all_features("footpaths", out_fields=["OBJECTID"],
                                geometry=False, page_size=2000,
                                max_features=total + 1000)
    assert len(rows) == total
    assert len({r["OBJECTID"] for r in rows}) == total      # no repeated pages


@pytest.mark.network
def test_live_layer_that_publishes_no_geometry_says_none_not_a_wrong_pin():
    """NIWA's coastal-landform answers geometry:null; lat/lng must be None."""
    rows = wcc_gis.features("coastal-landform", limit=5)
    assert rows
    assert all(r["lat"] is None and r["lng"] is None for r in rows)
    assert all(r["SHORE_TYPE"] for r in rows)               # attributes still arrive


@pytest.mark.network
def test_live_hilltop_unknown_site_says_why():
    with pytest.raises(wcc_gis.GisError) as err:
        wcc_gis.hilltop_data("No Such Site", "Stage", "PT1H")
    assert "No data for site" in str(err.value)


@pytest.mark.network
def test_live_hilltop_unknown_measurement_says_why():
    with pytest.raises(wcc_gis.GisError) as err:
        wcc_gis.hilltop_data(TAITA, "Banana", "PT1H")
    assert "No Data Source" in str(err.value)


@pytest.mark.network
def test_live_hilltop_unknown_site_measurement_list_names_the_problem():
    with pytest.raises(wcc_gis.GisError) as err:
        wcc_gis.hilltop_measurements("No Such Site")
    assert "No Measurements available" in str(err.value)


@pytest.mark.network
def test_live_hilltop_units_differ_per_measurement():
    assert wcc_gis.hilltop_units(TAITA, "Stage") == "mm"
    flow = wcc_gis.hilltop_units(TAITA, "Flow")
    assert flow and flow != "mm" and "sec" in flow


@pytest.mark.network
def test_live_hilltop_units_for_a_multi_item_measurement():
    """'Area' lives in a 15-item DataSource whose first <Units> is Stage's mm."""
    assert wcc_gis.hilltop_units(TAITA, "Area") == "sq m"


@pytest.mark.network
def test_live_hilltop_data_for_a_multi_item_measurement():
    readings = wcc_gis.hilltop_data(TAITA, "Area", "P1Y")
    assert readings
    assert all(r["units"] == "sq m" for r in readings)
    # A river cross-section, not the stage in mm (~24700).
    assert all(0 < r["value"] < 1000 for r in readings), readings[:3]


@pytest.mark.network
def test_live_hilltop_stage_and_flow_keep_their_own_units():
    stage = wcc_gis.hilltop_data(TAITA, "Stage", "PT1H")
    flow = wcc_gis.hilltop_data(TAITA, "Flow", "PT1H")
    assert stage and flow
    assert stage[-1]["units"] == "mm" and stage[-1]["value"] > 1000
    assert "sec" in flow[-1]["units"] and flow[-1]["value"] < 1000


@pytest.mark.network
def test_live_hilltop_time_interval_is_not_a_freshness_filter():
    """PT1H on a retired sensor still returns its last readings, from 2021."""
    readings = wcc_gis.hilltop_data(TAITA, "Water Temperature", "PT1H")
    assert readings
    assert readings[-1]["time"] < "2022", readings[-1]


@pytest.mark.network
def test_live_hilltop_measurements_are_deduplicated():
    names = wcc_gis.hilltop_measurements(TAITA)
    assert names and len(names) == len(set(names))
    assert "Stage" in names and "Flow" in names


@pytest.mark.network
def test_live_hilltop_sites_are_wgs84():
    sites = wcc_gis.hilltop_sites()
    assert len(sites) > 2000
    for site in sites[:50]:
        assert -48 < site["lat"] < -34
        assert 166 < site["lng"] < 179
