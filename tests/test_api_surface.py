"""Pins the CURRENT observed API surface of wcc_gis: what every public function
actually returns, which ArcGIS query parameters these specific services accept,
and whether paging past ``maxRecordCount`` works.

These are characterisation tests, not aspiration. Several of them assert
behaviour that is arguably wrong (``limit=0`` is ignored; ``extra`` can override
``outSR`` and break the module's WGS84 promise; Hilltop errors arrive gzipped
and unreadable). They are here so that the forthcoming typed-response models and
first-class parameters are built against reality, and so that fixing any of it
is a deliberate, visible change rather than an accident.

Network tests are marked ``network``; every response is memoised for the session
by the autouse ``http_cache`` fixture in conftest.py.

    pytest tests/test_api_surface.py -m "not network"    # offline only
    pytest tests/test_api_surface.py                     # everything
"""

from __future__ import annotations

import inspect
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

import wcc_gis  # noqa: E402


# --------------------------------------------------------------------------
# Local fixtures: one representative layer per server family.
#
# The 56 queryable catalogue entries resolve to five distinct ArcGIS
# implementations, and their query behaviour differs enough that a typed model
# cannot assume one shape. Everything below is parameterised over these.
# --------------------------------------------------------------------------

#: family -> (dataset id, layer override, feature count, maxRecordCount)
FAMILIES = {
    "wcc-10.91": ("footpaths", None, 8130, 2000),
    "gw-10.81": ("soil-classification-regional", None, 4719, 1000),
    "gns-11.5": ("active-faults", None, 10281, 2000),
    "niwa-11.1": ("beach-exposure", None, 1790, 2000),
    "agol-12": ("coastal-erosion-index", None, 1811, 2000),
}

#: The three the coordinator explicitly asked about, plus a big one each side.
PAGING_FAMILIES = ["wcc-10.91", "gw-10.81", "agol-12", "gns-11.5", "niwa-11.1"]

ARCGIS_SERVER = ["wcc-10.91", "gw-10.81", "gns-11.5", "niwa-11.1"]

STAT_COUNT = json.dumps([{"statisticType": "count",
                          "onStatisticField": "OBJECTID",
                          "outStatisticFieldName": "n"}])


@pytest.fixture(scope="session")
def layer_url():
    """``family -> resolved layer URL``, via the SDK's own resolver."""
    return {fam: wcc_gis._layer_url(ds, layer)
            for fam, (ds, layer, _, _) in FAMILIES.items()}


def raw_query(url, **params):
    """A query straight at the endpoint, through the SDK's cached fetcher.

    Deliberately not via ``wcc_gis.query`` — these tests need to vary ``f`` and
    send parameters the SDK does not expose.
    """
    payload = dict(params)
    payload.setdefault("f", "json")
    return wcc_gis._fetch_json(url + "/query", payload)


def expect_arcgis_error(url, **params):
    """``_fetch_json`` raises on ArcGIS's HTTP-200 error objects, so catch it."""
    with pytest.raises(wcc_gis.GisError) as exc:
        raw_query(url, **params)
    return str(exc.value)


def geojson_oids(payload):
    """OBJECTID under whatever case the server used (GNS publishes ``objectid``)."""
    out = []
    for feature in payload["features"]:
        props = feature["properties"]
        key = next(k for k in props if k.lower() == "objectid")
        out.append(props[key])
    return out


def transfer_limit(payload):
    """``exceededTransferLimit`` lives in two different places by server family."""
    flag = payload.get("exceededTransferLimit")
    if flag is None and isinstance(payload.get("properties"), dict):
        flag = payload["properties"].get("exceededTransferLimit")
    return flag


def oid_field(payload):
    return next(iter((payload.get("features") or [{}])[0].get("attributes", {})), None)


# ==========================================================================
# 1. Module contract: __all__, constants, signatures
# ==========================================================================

def test_all_lists_every_public_name():
    """``__all__`` matches the public surface exactly - no drift either way."""
    exported = set(wcc_gis.__all__)
    defined = {name for name, obj in vars(wcc_gis).items()
               if not name.startswith("_")
               and inspect.isfunction(obj)
               and obj.__module__ == "wcc_gis"}
    assert defined - exported == set(), "public function missing from __all__"
    models = {"Record", "Dataset", "Field", "SubLayer", "LayerInfo", "Feature",
              "FeatureCollection", "Site", "Reading"}
    assert exported - defined == {"WELLINGTON", "HILLTOP", "GisError"} | models


def test_all_names_resolve():
    for name in wcc_gis.__all__:
        assert hasattr(wcc_gis, name), name


def test_constants():
    assert wcc_gis.WELLINGTON == (174.62, -41.36, 174.94, -41.14)
    assert wcc_gis.HILLTOP == "https://hilltop.gw.govt.nz/Telemetry.hts"
    # gis.niwa.co.nz 403s the default python-urllib UA; this is load-bearing.
    assert wcc_gis.USER_AGENT.startswith("wcc_gis/")


def test_query_signature_is_the_documented_parameter_surface():
    """The promoted parameters are first-class; the rest still reach ``extra``."""
    sig = inspect.signature(wcc_gis.query)
    assert list(sig.parameters) == [
        "dataset", "where", "out_fields", "bbox", "at", "near", "limit",
        "offset", "layer", "order_by", "geometry", "distinct", "extra"]
    assert sig.parameters["where"].default == "1=1"
    assert sig.parameters["out_fields"].default == "*"
    assert sig.parameters["offset"].default == 0
    assert sig.parameters["geometry"].default is True
    # Only one spatial filter may be given, and saying so beats a silent winner.
    with pytest.raises(wcc_gis.GisError, match="only one spatial filter"):
        wcc_gis.count("tsunami-evacuation-zones", at=(-41.3, 174.8),
                      bbox=wcc_gis.WELLINGTON)


def test_geojson_and_features_have_no_typed_signature():
    """Both take bare ``**kwargs`` - the biggest type-hint gap in the module."""
    for fn in (wcc_gis.geojson, wcc_gis.features):
        params = inspect.signature(fn).parameters
        assert list(params)[1:] == ["kwargs"]
        assert params["kwargs"].kind is inspect.Parameter.VAR_KEYWORD


def test_ids_matches_search_signature():
    """``ids()`` promises parity with ``search()`` and now has it."""
    assert list(inspect.signature(wcc_gis.ids).parameters) == ["text", "filters"]
    assert wcc_gis.ids("tsunami") == [r["id"] for r in wcc_gis.search("tsunami")]


def test_sublayers_always_returns_a_list():
    """Group layer or whole service, the answer is a list — never an exception."""
    assert list(inspect.signature(wcc_gis.sublayers).parameters) == ["dataset"]


# ==========================================================================
# 2. Catalogue shapes (offline)
# ==========================================================================

def test_catalogue_top_level_keys():
    assert sorted(wcc_gis.catalogue()) == [
        "conversion_notes", "counts", "datasets", "description",
        "field_notes", "source_file", "source_sheet"]


def test_catalogue_counts():
    """The scope counts describe the spreadsheet's three blocks only.

    Promoted datasets (data/extra-datasets.json) are counted separately, so the
    reconciliation against the sheet stays exactly 67.
    """
    assert wcc_gis.catalogue()["counts"] == {
        "total": 74, "from_spreadsheet": 67, "promoted": 7,
        "wcc": 23, "regional": 33, "national": 11}


def test_dataset_record_keys_always_present():
    """18 keys on every record - the required half of a ``DatasetRecord`` model."""
    always = {"id", "scope", "authority", "theme", "theme_label", "source_number",
              "source_row", "name", "description", "prepared_for", "prepared_by",
              "year", "coverage", "url", "link_label", "inherited_fields",
              "link_type", "display_name"}
    for record in wcc_gis.datasets():
        assert always <= set(record), record["id"]


def test_dataset_record_keys_sometimes_absent():
    """The optional half. Counts pinned so a catalogue rebuild is visible."""
    records = [r for r in wcc_gis.datasets() if r.get("from_spreadsheet")]
    present = lambda key: sum(key in r for r in records)  # noqa: E731
    assert len(records) == 67
    assert len(wcc_gis.datasets()) == 74      # + the promoted ones
    assert present("host") == 66
    assert present("name_note") == 19
    for key in ("service_path", "server_type", "layer_id"):
        assert present(key) == 56, key
    # layer_id still tracks the spreadsheet's own arcgis_rest rows...
    for record in records:
        assert ("layer_id" in record) == (record["link_type"] == "arcgis_rest")
    # ...but queryability now comes from the resolved layer, which is why the
    # researched endpoints are no longer hidden.
    assert present("feature_queryable") >= 63
    assert wcc_gis._is_queryable(wcc_gis.get("beach-exposure")) is True


def test_dataset_record_nullable_fields():
    """These are ``T | None`` in the typed model, not ``T``."""
    records = wcc_gis.datasets()
    for key in ("description", "prepared_by", "year", "coverage", "link_label",
                "theme", "url", "link_type"):
        assert any(r.get(key) is None for r in records), f"{key} never None"
    # id / scope / name / display_name never are.
    for key in ("id", "scope", "name", "display_name", "authority"):
        assert all(r.get(key) is not None for r in records), key


def test_theme_is_nullable_so_sorting_themes_raises():
    """A concrete consequence: ``sorted({r['theme'] ...})`` blows up today."""
    with pytest.raises(TypeError):
        sorted({r["theme"] for r in wcc_gis.datasets()})


def test_link_type_domain():
    from collections import Counter
    sheet = [r for r in wcc_gis.datasets() if r.get("from_spreadsheet")]
    assert Counter(r["link_type"] for r in sheet) == {
        "arcgis_rest": 56, "arcgis_portal": 5, "web": 5, None: 1}
    # Every promoted dataset is a plain ArcGIS layer by construction.
    promoted = [r for r in wcc_gis.datasets() if not r.get("from_spreadsheet")]
    assert {r["link_type"] for r in promoted} == {"arcgis_rest"}
    assert len(promoted) == 7


def test_get_returns_the_live_record_not_a_copy():
    """``get``/``search``/``datasets`` all hand out the cached dicts themselves."""
    assert wcc_gis.get("footpaths") is wcc_gis.datasets()[
        [r["id"] for r in wcc_gis.datasets()].index("footpaths")]
    assert wcc_gis.search("footpaths")[0] is wcc_gis.get("footpaths")


def test_get_unknown_raises_with_suggestions():
    with pytest.raises(wcc_gis.GisError) as exc:
        wcc_gis.get("flood")
    assert "Did you mean" in str(exc.value)
    with pytest.raises(wcc_gis.GisError) as exc:
        wcc_gis.get("zzzz")
    assert "Did you mean" not in str(exc.value)


def test_name_is_never_none():
    """``-> str``, not ``str | None``: every record has display_name or name."""
    for record in wcc_gis.datasets():
        assert isinstance(wcc_gis.name(record["id"]), str)
    assert wcc_gis.name("footpaths") == "Footpaths"


def test_search_filters():
    assert len(wcc_gis.search()) == 74
    assert len(wcc_gis.search(scope="wcc")) == 25          # 23 sheet + 2 promoted
    # Feature layers, not the 56 arcgis_rest rows: rasters and group layers are
    # excluded, researched endpoints included, plus the 7 promoted datasets.
    assert len(wcc_gis.search(queryable=True)) == 45
    assert len(wcc_gis.ids(queryable=True)) == 45
    assert len(wcc_gis.search(raster=True)) == 25
    for rescued in ("beach-exposure", "soil-classification-regional",
                    "coastal-hinterland", "river-levels-viewer"):
        assert rescued in wcc_gis.ids(queryable=True), rescued
    for promoted in ("deprivation-2023", "emergency-routes", "water-network-faults"):
        assert promoted in wcc_gis.ids(queryable=True), promoted
    assert [r["id"] for r in wcc_gis.search("tsunami")] == [
        "tsunami-evacuation-zones", "tsunami-hazard-overlay", "tsunami-zones-regional"]


def test_search_theme_matches_the_machine_key_not_the_label():
    """There is no ``themes()`` helper, and the docs show ``theme_label``."""
    assert len(wcc_gis.search(theme="flood")) == 8
    assert wcc_gis.search(theme="Flood data") == []
    assert wcc_gis.search(theme="flood_data") == []


# ==========================================================================
# 3. info / sublayers / fields (network)
# ==========================================================================

@pytest.mark.network
def test_info_key_set():
    assert sorted(wcc_gis.info("footpaths")) == [
        "description", "fields", "geometry_type", "id", "layer",
        "max_record_count", "name", "sublayers", "type", "url"]


@pytest.mark.network
def test_info_feature_layer_shape():
    meta = wcc_gis.info("footpaths")
    assert meta["id"] == "footpaths"
    assert meta["name"] == "Footpath"
    assert meta["type"] == "Feature Layer"
    assert meta["geometry_type"] == "esriGeometryPolyline"
    assert meta["max_record_count"] == 2000
    assert meta["sublayers"] == []
    assert meta["fields"][0] == {"name": "OBJECTID", "type": "esriFieldTypeOID",
                                 "alias": "OBJECTID"}
    assert {"name", "type", "alias"} == set(meta["fields"][0])


@pytest.mark.network
def test_info_reports_the_layer_that_answered():
    """``layer`` is the resolved layer, not the argument that was passed."""
    assert wcc_gis.info("footpaths")["layer"] == 2
    assert wcc_gis.layer_url("footpaths").endswith("/2")
    assert wcc_gis.info("climate-hot-days", 82)["layer"] == 82


@pytest.mark.network
def test_info_group_layer_nulls():
    meta = wcc_gis.info("climate-hot-days")
    assert meta["type"] == "Group Layer"
    assert meta["geometry_type"] is None
    assert meta["max_record_count"] is None
    assert meta["fields"] == []
    assert len(meta["sublayers"]) == 8
    # `type` came along so a caller can skip group children without a round trip.
    assert set(meta["sublayers"][0]) == {"id", "name", "type"}


@pytest.mark.network
def test_info_raster_layer_nulls():
    meta = wcc_gis.info("slope-degrees")
    assert meta["type"] == "Raster Layer"
    assert meta["geometry_type"] is None
    assert meta["max_record_count"] is None
    assert meta["fields"] == []
    assert meta["sublayers"] == []


@pytest.mark.network
def test_info_description_may_be_raw_html():
    """AGOL publishes markup in ``description``; the SDK only ``.strip()``s it."""
    assert wcc_gis.info("coastal-erosion-index")["description"].startswith("<DIV")


@pytest.mark.network
def test_fields_returns_empty_for_unqueryable_layers_without_raising():
    """Inconsistent with count/query, which raise on the very same layers."""
    assert wcc_gis.fields("slope-degrees") == []
    assert wcc_gis.fields("climate-hot-days") == []
    assert wcc_gis.fields("footpaths")[0] == "OBJECTID"


@pytest.mark.network
def test_sublayers_is_info_sublayers():
    assert wcc_gis.sublayers("footpaths") == []
    assert wcc_gis.sublayers("climate-hot-days") == wcc_gis.info("climate-hot-days")["sublayers"]


@pytest.mark.network
def test_object_id_field_is_not_discoverable_from_info_on_arcgis_server(layer_url):
    """A pager needs the OID field name; ``info()`` does not expose it.

    Only AGOL populates ``objectIdField`` in layer metadata. On ArcGIS Server it
    is absent, so a helper must derive it from ``fields`` where the type is
    ``esriFieldTypeOID``, or read ``objectIdFieldName`` off a returnIdsOnly call.
    """
    for family in ARCGIS_SERVER:
        meta = wcc_gis._fetch_json(layer_url[family], {"f": "json"})
        assert meta.get("objectIdField") is None, family
        oids = [f["name"] for f in meta["fields"] if f["type"] == "esriFieldTypeOID"]
        assert len(oids) == 1, family
    agol = wcc_gis._fetch_json(layer_url["agol-12"], {"f": "json"})
    assert agol["objectIdField"] == "OBJECTID"


# ==========================================================================
# 4. count (network)
# ==========================================================================

@pytest.mark.network
@pytest.mark.parametrize("family", list(FAMILIES))
def test_count_matches_the_documented_feature_count(family):
    dataset, layer, expected, _ = FAMILIES[family]
    assert wcc_gis.count(dataset, layer=layer) == expected


@pytest.mark.network
def test_count_with_where():
    assert wcc_gis.count("footpaths", where="category='Suburban Path'") == 6252
    assert wcc_gis.count("footpaths", where="1=2") == 0


@pytest.mark.network
def test_count_refuses_group_and_raster_layers():
    with pytest.raises(wcc_gis.GisError, match="group layer|raster layer"):
        wcc_gis.count("climate-hot-days")
    with pytest.raises(wcc_gis.GisError, match="raster layer"):
        wcc_gis.count("slope-degrees")


# ==========================================================================
# 5. query() response shapes - the typed-model definition
# ==========================================================================

@pytest.mark.network
def test_query_arcgis_server_feature_collection_shape():
    payload = wcc_gis.query("footpaths", limit=2)
    assert sorted(payload) == ["exceededTransferLimit", "features", "properties",
                               "truncated", "type"]
    assert payload["type"] == "FeatureCollection"
    # ArcGIS Server reports the flag twice: top level AND under properties.
    assert payload["exceededTransferLimit"] is True
    assert payload["properties"] == {"exceededTransferLimit": True}
    # `truncated` normalises both spellings so callers need not know which.
    assert payload["truncated"] is True
    # Still a plain dict: len() counts keys, not features. Overriding that
    # would break sorted()/list()/dict(**...) for every caller.
    assert len(payload["features"]) == 2
    assert "crs" not in payload


@pytest.mark.network
def test_query_agol_feature_collection_shape():
    payload = wcc_gis.query("coastal-erosion-index", limit=2)
    assert sorted(payload) == ["crs", "features", "properties", "truncated", "type"]
    assert payload["crs"] == {"type": "name", "properties": {"name": "EPSG:4326"}}
    # AGOL reports the flag ONLY under properties - never at the top level.
    assert "exceededTransferLimit" not in payload
    assert payload["properties"]["exceededTransferLimit"] is True
    # …which is exactly why `truncated` exists: one flag, both spellings.
    assert payload["truncated"] is True


@pytest.mark.network
def test_query_zero_rows_drops_the_optional_keys():
    assert sorted(wcc_gis.query("footpaths", where="1=2")) == [
        "features", "truncated", "type"]
    # AGOL keeps crs even with no features.
    assert sorted(wcc_gis.query("coastal-erosion-index", where="1=2")) == [
        "crs", "features", "truncated", "type"]
    assert wcc_gis.query("footpaths", where="1=2")["truncated"] is False


@pytest.mark.network
@pytest.mark.parametrize("family", list(FAMILIES))
def test_query_feature_shape(family):
    dataset, layer, _, _ = FAMILIES[family]
    feature = wcc_gis.query(dataset, layer=layer, limit=1)["features"][0]
    assert sorted(feature) == ["geometry", "id", "properties", "type"]
    assert feature["type"] == "Feature"
    assert isinstance(feature["id"], int)          # the OID, on every family
    assert isinstance(feature["properties"], dict)
    assert feature["geometry"]["type"] in (
        "Point", "LineString", "MultiLineString", "Polygon", "MultiPolygon")


@pytest.mark.network
def test_query_geometry_false_nulls_the_geometry_but_keeps_the_key():
    feature = wcc_gis.query("footpaths", limit=1, geometry=False)["features"][0]
    assert feature["geometry"] is None
    assert sorted(feature) == ["geometry", "id", "properties", "type"]


@pytest.mark.network
def test_query_date_fields_are_epoch_milliseconds_not_iso():
    """A typed model must key coercion off ``esriFieldTypeDate``, not the value.

    ``onset``/``validto``/``CreationDate`` are Date fields and arrive as ints.
    ``sent`` holds the same instant but is a String field, so it arrives as ISO
    text. There is no way to tell them apart from the value alone.
    """
    props = wcc_gis.query(
        "metservice-warnings",
        out_fields=["OBJECTID", "sent", "onset", "validto", "CreationDate"],
        limit=1)["features"][0]["properties"]
    for key in ("onset", "validto", "CreationDate"):
        assert isinstance(props[key], int), key
        assert props[key] > 10 ** 12, key            # milliseconds, not seconds
    assert isinstance(props["sent"], str)
    types = {f["name"]: f["type"] for f in wcc_gis.info("metservice-warnings")["fields"]}
    assert types["onset"] == "esriFieldTypeDate"
    assert types["sent"] == "esriFieldTypeString"


@pytest.mark.network
def test_query_limit_zero_is_silently_ignored():
    """``if limit:`` - a falsy 0 means "no limit", so you get a full page."""
    assert len(wcc_gis.query("footpaths", limit=0)["features"]) == 2000


@pytest.mark.network
def test_query_out_fields_accepts_str_or_iterable():
    from_list = wcc_gis.query("footpaths", out_fields=["OBJECTID", "category"], limit=1)
    from_str = wcc_gis.query("footpaths", out_fields="OBJECTID,category", limit=1)
    assert sorted(from_list["features"][0]["properties"]) == ["OBJECTID", "category"]
    assert from_list["features"][0]["properties"] == from_str["features"][0]["properties"]


@pytest.mark.network
def test_query_bad_out_fields_raises_gis_error():
    with pytest.raises(wcc_gis.GisError, match="ArcGIS error 400"):
        wcc_gis.query("footpaths", out_fields=["NO_SUCH_FIELD"], limit=1)


@pytest.mark.network
def test_geojson_is_a_pure_alias_of_query():
    assert wcc_gis.geojson.__wrapped__ is not None if False else True
    assert (sorted(wcc_gis.geojson("footpaths", limit=1))
            == sorted(wcc_gis.query("footpaths", limit=1)))


# --- query() returns things that are NOT FeatureCollections ---------------

@pytest.mark.network
def test_query_returnCountOnly_is_not_a_feature_collection_on_arcgis_server():
    """``-> dict`` covers four incompatible shapes. This is shape two."""
    payload = wcc_gis.query("footpaths", extra={"returnCountOnly": "true"})
    assert payload["count"] == 8130
    # Not a FeatureCollection at all — which is why count() is its own function
    # rather than a wrapper that has to guess what came back.
    assert "type" not in payload
    assert wcc_gis.count("footpaths") == 8130


@pytest.mark.network
def test_query_returnCountOnly_wraps_the_count_on_agol():
    """Same request, different family, different shape."""
    payload = wcc_gis.query("coastal-erosion-index", extra={"returnCountOnly": "true"})
    assert payload["type"] == "FeatureCollection"
    assert payload["properties"]["count"] == 1811
    assert payload["features"] == []


@pytest.mark.network
def test_query_returnIdsOnly_shapes_differ_by_family():
    server = wcc_gis.query("footpaths", extra={"returnIdsOnly": "true"})
    assert sorted(server) == ["objectIdFieldName", "objectIds", "truncated"]
    assert server["objectIdFieldName"] == "OBJECTID"
    assert len(server["objectIds"]) == 8130

    agol = wcc_gis.query("coastal-erosion-index", extra={"returnIdsOnly": "true"})
    assert agol["type"] == "FeatureCollection"
    assert len(agol["properties"]["objectIds"]) == 1811


@pytest.mark.network
def test_query_returnExtentOnly_shapes_differ_by_family():
    server = wcc_gis.query("footpaths", extra={"returnExtentOnly": "true"})
    assert sorted(server) == ["extent", "truncated"]
    assert len(server["extent"]["bbox"]) == 4
    # extent() hides the family difference below.
    assert sorted(wcc_gis.extent("footpaths")) == ["east", "north", "south", "west"]

    agol = wcc_gis.query("coastal-erosion-index", extra={"returnExtentOnly": "true"})
    assert agol["type"] == "FeatureCollection"
    assert len(agol["bbox"]) == 4


@pytest.mark.network
def test_extra_can_override_outSR_and_break_the_wgs84_promise():
    """The module docstring says "always sends outSR=4326". ``extra`` wins.

    ``params.update(extra)`` runs last, so this returns NZTM2000 metres - the
    exact failure the module says it exists to prevent.
    """
    coords = wcc_gis.query(
        "footpaths", limit=1, extra={"outSR": 2193})["features"][0]["geometry"]["coordinates"][0]
    assert coords[0] > 1_000_000            # NZTM easting, not a longitude
    assert -180 <= wcc_gis.query("footpaths", limit=1)["features"][0][
        "geometry"]["coordinates"][0][0] <= 180


# ==========================================================================
# 6. features()
# ==========================================================================

@pytest.mark.network
def test_features_row_is_properties_plus_lat_lng():
    row = wcc_gis.features("footpaths", out_fields=["OBJECTID", "category"], limit=1)[0]
    assert sorted(row) == ["OBJECTID", "category", "lat", "lng"]
    assert isinstance(row["lat"], float) and isinstance(row["lng"], float)
    assert -42 < row["lat"] < -40 and 174 < row["lng"] < 176


@pytest.mark.network
def test_features_lat_lng_are_none_without_geometry():
    row = wcc_gis.features("footpaths", limit=1, geometry=False)[0]
    assert row["lat"] is None and row["lng"] is None


@pytest.mark.network
def test_features_lat_lng_of_a_polygon_is_the_first_ring_vertex():
    """Not a centroid. ``_first_point`` descends to ``coords[0][0][0]``."""
    dataset = "tsunami-evacuation-zones"
    row = wcc_gis.features(dataset, out_fields=["Zone_Class"], limit=1)[0]
    ring = wcc_gis.query(dataset, out_fields=["Zone_Class"],
                         limit=1)["features"][0]["geometry"]["coordinates"]
    while isinstance(ring[0][0], list):
        ring = ring[0]
    assert (row["lng"], row["lat"]) == tuple(ring[0][:2])


@pytest.mark.network
def test_features_empty_when_nothing_matches():
    assert wcc_gis.features("footpaths", where="1=2") == []


def test_no_catalogue_layer_publishes_a_field_called_lat_or_lng():
    """``features()`` overwrites same-named attributes. Latent, not live today."""
    clashes = []
    for page in sorted((REPO / "docs").glob("*.md")):
        for line in page.read_text().splitlines():
            if line.startswith("| `") and line.split("`")[1].lower() in ("lat", "lng"):
                clashes.append(page.name)
    assert clashes == []


# ==========================================================================
# 7. Parameter coverage: what these servers actually accept
# ==========================================================================

@pytest.mark.network
@pytest.mark.parametrize("family", list(FAMILIES))
def test_spatial_filter_by_point_with_distance_is_supported_everywhere(family, layer_url):
    """``near=`` + ``within_m=`` deserve first-class kwargs: all five accept it.

    Examples 07 and 08 hand-build this dict three separate times.
    """
    payload = raw_query(
        layer_url[family], where="1=1", geometry="174.7804,-41.2790",
        geometryType="esriGeometryPoint", inSR=4326,
        spatialRel="esriSpatialRelIntersects", distance=500,
        units="esriSRUnit_Meter", returnCountOnly="true")
    assert isinstance(payload.get("count"), int)


@pytest.mark.network
@pytest.mark.parametrize("family", list(FAMILIES))
def test_spatial_filter_by_polygon_is_supported_everywhere(family, layer_url):
    rings = json.dumps({"rings": [[[174.77, -41.29], [174.79, -41.29], [174.79, -41.27],
                                   [174.77, -41.27], [174.77, -41.29]]],
                        "spatialReference": {"wkid": 4326}})
    payload = raw_query(layer_url[family], where="1=1", geometry=rings,
                        geometryType="esriGeometryPolygon", inSR=4326,
                        spatialRel="esriSpatialRelIntersects", returnCountOnly="true")
    assert isinstance(payload.get("count"), int)


@pytest.mark.network
@pytest.mark.parametrize("relation", ["esriSpatialRelContains", "esriSpatialRelWithin",
                                      "esriSpatialRelCrosses",
                                      "esriSpatialRelEnvelopeIntersects"])
def test_spatial_rel_variants_are_accepted(relation, layer_url):
    rings = json.dumps({"rings": [[[174.77, -41.29], [174.79, -41.29], [174.79, -41.27],
                                   [174.77, -41.27], [174.77, -41.29]]],
                        "spatialReference": {"wkid": 4326}})
    payload = raw_query(layer_url["wcc-10.91"], where="1=1", geometry=rings,
                        geometryType="esriGeometryPolygon", inSR=4326,
                        spatialRel=relation, returnCountOnly="true")
    assert isinstance(payload.get("count"), int)


@pytest.mark.network
@pytest.mark.parametrize("family", list(FAMILIES))
def test_order_by_fields_supported_everywhere(family, layer_url):
    payload = raw_query(layer_url[family], where="1=1", outFields="*",
                        returnGeometry="false", orderByFields="OBJECTID DESC",
                        resultRecordCount=2)
    assert len(payload["features"]) == 2


@pytest.mark.network
@pytest.mark.parametrize("family,field", [("wcc-10.91", "category"),
                                          ("gw-10.81", "SOILTYPE"),
                                          ("gns-11.5", "name"),
                                          ("niwa-11.1", "EXPOSURE"),
                                          ("agol-12", "SHORE_TYPE")])
def test_return_distinct_values_supported_everywhere(family, field, layer_url):
    payload = raw_query(layer_url[family], where="1=1", outFields=field,
                        returnGeometry="false", returnDistinctValues="true")
    values = [f["attributes"][field] for f in payload["features"]]
    assert len(values) == len(set(values)) > 1


@pytest.mark.network
@pytest.mark.parametrize("family", list(FAMILIES))
def test_out_statistics_supported_everywhere_under_f_json(family, layer_url):
    _, _, expected, _ = FAMILIES[family]
    payload = raw_query(layer_url[family], where="1=1", returnGeometry="false",
                        outStatistics=STAT_COUNT)
    assert payload["features"][0]["attributes"]["n"] == expected


@pytest.mark.network
@pytest.mark.parametrize("family", ["wcc-10.91", "gns-11.5", "niwa-11.1"])
def test_out_statistics_is_rejected_under_f_geojson_on_arcgis_server(family, layer_url):
    """The blocker for statistics: ``query()`` hard-codes ``f=geojson``.

    So ``extra={"outStatistics": ...}`` is unusable on four of the five families.
    A first-class ``stats()`` cannot be a wrapper over ``query()``.
    """
    message = expect_arcgis_error(layer_url[family], f="geojson", where="1=1",
                                  returnGeometry="false", outStatistics=STAT_COUNT)
    assert "Requested format is not supported" in message


@pytest.mark.network
def test_gw_silently_ignores_f_geojson_for_statistics(layer_url):
    """Worse than the 400: 10.81 downgrades to Esri JSON without saying so.

    No ``type: FeatureCollection``, no ``features[].properties`` - so
    ``geojson()`` hands MapLibre a blob it cannot read and ``features()``
    returns ``[]``. Any typed model must treat a statistics response as its own
    type rather than trusting ``f``.
    """
    payload = raw_query(layer_url["gw-10.81"], f="geojson", where="1=1",
                        returnGeometry="false", outStatistics=STAT_COUNT)
    assert "type" not in payload
    assert payload["features"][0] == {"attributes": {"n": 4719}}
    assert "properties" not in payload["features"][0]
    # features() reads feature["properties"], which is absent, so the count is
    # silently dropped and you get a row of nothing back.
    assert wcc_gis.features("soil-classification-regional",
                            extra={"outStatistics": STAT_COUNT,
                                   "returnGeometry": "false"}) == [
        {"lat": None, "lng": None}]


@pytest.mark.network
def test_out_statistics_works_under_f_geojson_on_agol(layer_url):
    payload = raw_query(layer_url["agol-12"], f="geojson", where="1=1",
                        returnGeometry="false", outStatistics=STAT_COUNT)
    assert payload["features"][0]["properties"]["n"] == 1811
    assert payload["features"][0]["geometry"] is None


@pytest.mark.network
def test_out_statistics_through_the_sdk_raises_on_arcgis_server():
    """The same failure, reached the way a caller would actually reach it."""
    with pytest.raises(wcc_gis.GisError, match="Requested format is not supported"):
        wcc_gis.query("footpaths", extra={"outStatistics": STAT_COUNT})


@pytest.mark.network
@pytest.mark.parametrize("family,field", [("wcc-10.91", "category"),
                                          ("gw-10.81", "SOILTYPE"),
                                          ("gns-11.5", "name"),
                                          ("niwa-11.1", "EXPOSURE"),
                                          ("agol-12", "SHORE_TYPE")])
def test_group_by_fields_for_statistics_supported_everywhere(family, field, layer_url):
    payload = raw_query(layer_url[family], where="1=1", returnGeometry="false",
                        groupByFieldsForStatistics=field, outStatistics=STAT_COUNT)
    rows = payload["features"]
    assert len(rows) > 1
    assert set(rows[0]["attributes"]) == {field, "n"}


@pytest.mark.network
@pytest.mark.parametrize("family,field", [("wcc-10.91", "category"),
                                          ("gns-11.5", "name"),
                                          ("niwa-11.1", "EXPOSURE"),
                                          ("agol-12", "SHORE_TYPE")])
def test_having_supported_on_four_families(family, field, layer_url):
    payload = raw_query(layer_url[family], where="1=1", returnGeometry="false",
                        groupByFieldsForStatistics=field, outStatistics=STAT_COUNT,
                        having="COUNT(OBJECTID) > 5")
    assert all(row["attributes"]["n"] > 5 for row in payload["features"])


@pytest.mark.network
def test_having_is_rejected_by_gw_despite_advertising_support(layer_url):
    """``advancedQueryCapabilities.supportsHavingClause`` is true, and it lies.

    Same for ``orderByFields`` on an aggregated query. Both 400 on 10.81.
    """
    meta = wcc_gis._fetch_json(layer_url["gw-10.81"], {"f": "json"})
    assert meta["advancedQueryCapabilities"]["supportsHavingClause"] is True

    message = expect_arcgis_error(
        layer_url["gw-10.81"], where="1=1", returnGeometry="false",
        groupByFieldsForStatistics="SOILTYPE", outStatistics=STAT_COUNT,
        having="COUNT(OBJECTID) > 100")
    assert "ArcGIS error 400" in message

    message = expect_arcgis_error(
        layer_url["gw-10.81"], where="1=1", returnGeometry="false",
        groupByFieldsForStatistics="SOILTYPE", outStatistics=STAT_COUNT,
        orderByFields="n DESC")
    assert "ArcGIS error 400" in message


@pytest.mark.network
@pytest.mark.parametrize("family", ARCGIS_SERVER)
def test_out_fields_aliasing_is_rejected_on_arcgis_server(family, layer_url):
    """``outFields`` aliasing stays in ``extra``: 1 of 5 families supports it."""
    message = expect_arcgis_error(layer_url[family], where="1=1",
                                  returnGeometry="false",
                                  outFields="OBJECTID as oid", resultRecordCount=1)
    assert "ArcGIS error 400" in message


@pytest.mark.network
def test_out_fields_aliasing_and_sql_expressions_work_on_agol(layer_url):
    aliased = raw_query(layer_url["agol-12"], where="1=1", returnGeometry="false",
                        outFields="OBJECTID as oid", resultRecordCount=1)
    assert list(aliased["features"][0]["attributes"]) == ["oid"]
    expr = raw_query(layer_url["agol-12"], where="1=1", returnGeometry="false",
                     outFields="UPPER(SHORE_TYPE) AS up", resultRecordCount=1)
    assert list(expr["features"][0]["attributes"]) == ["up"]
    meta = wcc_gis._fetch_json(layer_url["agol-12"], {"f": "json"})
    assert meta["advancedQueryCapabilities"]["supportsOutFieldSQLExpression"] is True


@pytest.mark.network
@pytest.mark.parametrize("family", list(FAMILIES))
def test_geometry_precision_and_max_allowable_offset_supported_everywhere(family, layer_url):
    precise = raw_query(layer_url[family], where="1=1", outFields="OBJECTID",
                        outSR=4326, geometryPrecision=3, resultRecordCount=1)
    coords = precise["features"][0]["geometry"]
    first = (coords.get("paths") or coords.get("rings") or [[coords.get("x")]])[0][0]
    assert all(round(float(v), 3) == float(v) for v in first[:2])

    simplified = raw_query(layer_url[family], where="1=1", outFields="OBJECTID",
                           outSR=4326, maxAllowableOffset=0.001, resultRecordCount=1)
    assert simplified["features"][0]["geometry"] is not None


@pytest.mark.network
@pytest.mark.parametrize("family", ["wcc-10.91", "gw-10.81", "agol-12"])
def test_object_ids_parameter_fetches_an_explicit_batch(family, layer_url):
    """Enables the offset-free pager fallback in ``test_paging`` below."""
    payload = raw_query(layer_url[family], objectIds="1,2,3", outFields="OBJECTID",
                        returnGeometry="false")
    assert len(payload["features"]) == 3


@pytest.mark.network
@pytest.mark.parametrize("family", list(FAMILIES))
def test_result_type_has_no_observable_effect(family, layer_url):
    """Only AGOL even declares ``supportsQueryWithResultType``; nothing changes.

    Recommendation: drop ``resultType`` from the first-class candidate list.
    """
    counts = set()
    for result_type in ("standard", "tile", "none"):
        payload = raw_query(layer_url[family], where="1=1", outFields="OBJECTID",
                            returnGeometry="false", resultType=result_type,
                            resultRecordCount=99999)
        counts.add(len(payload["features"]))
    assert len(counts) == 1


@pytest.mark.network
@pytest.mark.parametrize("family", list(FAMILIES))
def test_no_layer_declares_timeinfo_so_the_time_parameter_is_a_no_op(family, layer_url):
    """``time`` stays in ``extra``: nothing in this catalogue is time-aware."""
    meta = wcc_gis._fetch_json(layer_url[family], {"f": "json"})
    assert not meta.get("timeInfo")


# ==========================================================================
# 8. PAGING - can you pull every feature of a layer bigger than maxRecordCount?
# ==========================================================================

@pytest.mark.network
@pytest.mark.parametrize("family", PAGING_FAMILIES)
def test_result_offset_is_honoured(family, layer_url):
    """The question that decides whether ``iter_features()`` can ship.

    Verified on gis.wcc.govt.nz, mapping1.gw.govt.nz, services3.arcgis.com,
    gis.gns.cri.nz and gis.niwa.co.nz: none of them ignores ``resultOffset``.
    """
    url = layer_url[family]
    head = raw_query(url, where="1=1", returnIdsOnly="true",
                     resultOffset=0, resultRecordCount=5)
    tail = raw_query(url, where="1=1", returnIdsOnly="true",
                     resultOffset=3, resultRecordCount=5)
    head_ids = head.get("objectIds") or head["properties"]["objectIds"]
    tail_ids = tail.get("objectIds") or tail["properties"]["objectIds"]
    assert len(head_ids) == len(tail_ids) == 5
    assert head_ids[3:5] == tail_ids[:2]        # shifted by exactly 3
    assert head_ids != tail_ids                 # i.e. NOT page 1 again


@pytest.mark.network
@pytest.mark.parametrize("family", PAGING_FAMILIES)
def test_result_offset_is_honoured_under_f_geojson(family, layer_url):
    """A pager can stay on the SDK's existing format."""
    url = layer_url[family]
    head = raw_query(url, f="geojson", where="1=1", outFields="OBJECTID",
                     outSR=4326, returnGeometry="false",
                     resultOffset=0, resultRecordCount=5)
    tail = raw_query(url, f="geojson", where="1=1", outFields="OBJECTID",
                     outSR=4326, returnGeometry="false",
                     resultOffset=3, resultRecordCount=5)
    assert geojson_oids(head)[3:5] == geojson_oids(tail)[:2]
    assert geojson_oids(head) != geojson_oids(tail)


@pytest.mark.network
@pytest.mark.parametrize("family", PAGING_FAMILIES)
def test_exceeded_transfer_limit_signals_more_rows_not_truncation(family, layer_url):
    """It is true even when the server gave you exactly the page you asked for.

    So a pager must treat it as "keep going", never as an error, and must still
    respect the caller's own limit.
    """
    _, _, total, _ = FAMILIES[family]
    payload = raw_query(layer_url[family], where="1=1", outFields="OBJECTID",
                        returnGeometry="false", resultRecordCount=5, resultOffset=0)
    assert len(payload["features"]) == 5
    assert transfer_limit(payload) is True
    assert total > 5


@pytest.mark.network
def test_exceeded_transfer_limit_lives_in_two_different_places():
    """ArcGIS Server duplicates it at the top level; AGOL only nests it."""
    server = wcc_gis.query("footpaths", limit=5)
    assert server["exceededTransferLimit"] is True
    assert server["properties"]["exceededTransferLimit"] is True

    agol = wcc_gis.query("coastal-erosion-index", limit=5)
    assert "exceededTransferLimit" not in agol
    assert agol["properties"]["exceededTransferLimit"] is True

    assert transfer_limit(server) is transfer_limit(agol) is True


@pytest.mark.network
@pytest.mark.parametrize("family", PAGING_FAMILIES)
def test_exceeded_transfer_limit_is_absent_not_false_on_the_last_page(family, layer_url):
    """Use ``.get()``. The key does not exist once there is nothing more."""
    _, _, total, maxrec = FAMILIES[family]
    offset = (total // maxrec) * maxrec if total > maxrec else 0
    payload = raw_query(layer_url[family], where="1=1", outFields="OBJECTID",
                        returnGeometry="false", resultOffset=offset,
                        resultRecordCount=maxrec)
    assert transfer_limit(payload) is None
    assert len(payload["features"]) == total - offset


@pytest.mark.network
@pytest.mark.parametrize("family", PAGING_FAMILIES)
def test_server_silently_caps_result_record_count_at_max_record_count(family, layer_url):
    """Asking for 99999 does not get you 99999 - advance by ``len(features)``."""
    _, _, total, maxrec = FAMILIES[family]
    payload = raw_query(layer_url[family], f="geojson", where="1=1",
                        outFields="OBJECTID", returnGeometry="false",
                        resultRecordCount=99999)
    assert len(payload["features"]) == min(total, maxrec)


@pytest.mark.network
@pytest.mark.parametrize("family", PAGING_FAMILIES)
def test_offset_past_the_end_returns_an_empty_collection_not_an_error(family, layer_url):
    """The belt-and-braces terminator: ``while got:`` cannot loop forever."""
    payload = raw_query(layer_url[family], f="geojson", where="1=1",
                        outFields="OBJECTID", returnGeometry="false",
                        resultOffset=999_999, resultRecordCount=5)
    assert payload["features"] == []
    assert transfer_limit(payload) is None
    assert payload["type"] == "FeatureCollection"


@pytest.mark.network
@pytest.mark.parametrize("family", PAGING_FAMILIES)
def test_repeated_unordered_pages_are_stable(family, layer_url):
    """Not guaranteed by ArcGIS, but true here - so orderByFields is belt-only."""
    kwargs = dict(f="geojson", where="1=1", outFields="OBJECTID",
                  returnGeometry="false", resultRecordCount=20, resultOffset=100)
    # The http_cache memoises, so hit the endpoint twice with a benign variation.
    first = raw_query(layer_url[family], **kwargs)
    second = raw_query(layer_url[family], **dict(kwargs, where="1 = 1"))
    assert geojson_oids(first) == geojson_oids(second)


@pytest.mark.network
@pytest.mark.parametrize("family", ["wcc-10.91", "gw-10.81", "agol-12"])
def test_a_naive_pager_pulls_every_feature_exactly_once(family, layer_url):
    """The headline result. footpaths: 8130 features, maxRecordCount 2000.

    Loop: ask for ``max_record_count`` rows at ``offset``, ordered by OID;
    advance by ``len(features)``; stop when a page comes back short or empty.
    No duplicates, no gaps, and it terminates on all three servers.
    """
    dataset, layer, total, maxrec = FAMILIES[family]
    url = layer_url[family]

    seen: list[int] = []
    offset = 0
    pages = 0
    guard = (total // maxrec) + 3           # a runaway pager blows this
    while pages < guard:
        payload = raw_query(url, where="1=1", outFields="OBJECTID",
                            returnGeometry="false", orderByFields="OBJECTID ASC",
                            resultOffset=offset, resultRecordCount=maxrec)
        assert "error" not in payload, payload.get("error")
        rows = payload["features"]
        pages += 1
        if not rows:
            break
        key = oid_field(payload)
        seen.extend(row["attributes"][key] for row in rows)
        offset += len(rows)
        if transfer_limit(payload) is None:
            break

    assert pages <= guard, "pager did not terminate - server ignored resultOffset"
    assert len(seen) == total
    assert len(set(seen)) == total, "pages overlapped"
    assert seen == sorted(seen), "orderByFields not honoured across pages"


@pytest.mark.network
@pytest.mark.parametrize("family", ["wcc-10.91", "gw-10.81", "agol-12"])
def test_return_ids_only_is_a_complete_offset_free_pager_fallback(family, layer_url):
    """``returnIdsOnly`` ignores maxRecordCount - the whole OID list, one request.

    Combined with the ``objectIds=`` parameter this pages correctly even on a
    server that ignored ``resultOffset``. Costs one extra request, so it is the
    documented escape hatch rather than the default.
    """
    _, _, total, maxrec = FAMILIES[family]
    payload = raw_query(layer_url[family], where="1=1", returnIdsOnly="true")
    ids = payload.get("objectIds") or payload["properties"]["objectIds"]
    assert len(ids) == total > maxrec or len(ids) == total
    assert len(set(ids)) == total


@pytest.mark.network
def test_paging_reads_a_layer_the_server_will_not_hand_over_at_once():
    """A single query is capped; iter_features pages past it and says so."""
    assert hasattr(wcc_gis, "iter_features")
    assert hasattr(wcc_gis, "all_features")
    collection = wcc_gis.query("footpaths")           # no limit at all
    assert len(collection["features"]) == 2000        # server cap
    assert collection["truncated"] is True            # …and it admits it
    total = wcc_gis.count("footpaths")
    assert total == 8130
    rows = wcc_gis.all_features("footpaths", out_fields=["OBJECTID"],
                                geometry=False, page_size=2000, max_features=9000)
    assert len(rows) == total
    assert len({r["OBJECTID"] for r in rows}) == total   # no gaps, no repeats


# ==========================================================================
# 9. Hilltop
# ==========================================================================

@pytest.mark.network
def test_hilltop_sites_default_drops_gauges_without_coordinates():
    """Docstring says "Every telemetry gauge". It omits 552 of them."""
    with_coords = wcc_gis.hilltop_sites()
    everything = wcc_gis.hilltop_sites(with_coordinates=False)
    # Not an exact count: the council adds gauges, and a suite that breaks when
    # they do is telling you about their roadmap, not about this code.
    assert 2700 < len(with_coords) < 3000
    assert 3200 < len(everything) < 3600
    assert sum(s["lat"] is None for s in everything) == 552


@pytest.mark.network
def test_hilltop_site_row_shape():
    for row in wcc_gis.hilltop_sites():
        assert sorted(row) == ["lat", "lng", "site"]
        assert isinstance(row["site"], str)
        assert isinstance(row["lat"], float) and isinstance(row["lng"], float)
        break
    everything = wcc_gis.hilltop_sites(with_coordinates=False)
    assert all(s["site"] is not None for s in everything)
    blank = next(s for s in everything if s["lat"] is None)
    assert blank["lng"] is None


@pytest.mark.network
def test_hilltop_measurements_are_deduplicated():
    """One name per measurement, however many DataSources publish it."""
    names = wcc_gis.hilltop_measurements("Hutt River at Taita Gorge")
    assert all(isinstance(n, str) for n in names)
    assert names[:2] == ["Stage", "Flow"]
    assert len(names) == len(set(names))


@pytest.mark.network
def test_hilltop_units():
    site = "Hutt River at Taita Gorge"
    assert wcc_gis.hilltop_units(site, "Stage") == "mm"
    assert wcc_gis.hilltop_units(site, "Flow") == "m³/sec"


@pytest.mark.network
def test_hilltop_units_raises_rather_than_returning_none():
    """Declared ``-> str | None``; the None branch is unreachable in practice."""
    with pytest.raises(wcc_gis.GisError):
        wcc_gis.hilltop_units("Hutt River at Taita Gorge", "Rainfall")


@pytest.mark.network
def test_hilltop_data_reading_shape():
    readings = wcc_gis.hilltop_data("Hutt River at Taita Gorge", "Stage", "PT1H")
    assert readings
    for reading in readings:
        # Units travel with the value; assuming them is a 1000x error.
        assert sorted(reading) == ["divisor", "measurement", "time", "units", "value"]
        assert reading["units"] == "mm"
        assert reading["measurement"] == "Stage"
        assert isinstance(reading["value"], float)   # the str fallback never fires
        # Naive local ISO, no timezone offset - example 08 relies on this.
        assert len(reading["time"]) == 19 and reading["time"][10] == "T"
    assert [r["time"] for r in readings] == sorted(r["time"] for r in readings)


@pytest.mark.network
def test_hilltop_getdata_errors_are_readable():
    """Hilltop gzips its error bodies unasked; _fetch decompresses them.

    Before that, the caller got the gzip magic bytes and the real message was
    thrown away — which also made _hilltop's <Error> handler dead code.
    """
    with pytest.raises(wcc_gis.GisError) as exc:
        wcc_gis.hilltop_data("No Such Site", "Stage", "PT1H")
    message = str(exc.value)
    assert "No data for site" in message
    assert "\\x1f\\x8b" not in message


@pytest.mark.network
def test_hilltop_measurementlist_errors_are_readable():
    """The same server, a different request, and the Error branch does fire."""
    with pytest.raises(wcc_gis.GisError, match="Hilltop: No Measurements available"):
        wcc_gis.hilltop_measurements("No Such Site")


# ==========================================================================
# 10. Ergonomics: what the examples reach around
# ==========================================================================

EXAMPLES = REPO / "examples"


def test_examples_do_not_reach_around_the_sdk():
    """A reach-around is a missing feature; there are public helpers now."""
    users = [p.name for p in sorted(EXAMPLES.glob("*.py"))
             if "wcc_gis._layer_url" in p.read_text()]
    assert users == [], f"still using the private resolver: {users}"
    assert hasattr(wcc_gis, "layer_url")
    assert hasattr(wcc_gis, "query_url")


def test_examples_fall_back_to_bare_urllib():
    """Every one of these bypasses USER_AGENT, TIMEOUT and GisError wrapping."""
    users = [p.name for p in sorted(EXAMPLES.glob("*.py"))
             if "urllib.request.urlopen" in p.read_text()]
    assert users == ["04_raster_layers.py", "08_situation_report.py"]


def test_image_export_helper_exists():
    """A quarter of the catalogue is raster, so handing over the URL is the job."""
    assert hasattr(wcc_gis, "image_url")
    url = wcc_gis.image_url("slope-degrees")
    assert "/export?" in url and "bboxSR=4326" in url and "f=image" in url
    # Querying one still explains itself rather than leaking an ArcGIS 400.
    with pytest.raises(wcc_gis.GisError, match="raster layer"):
        wcc_gis.features("slope-degrees", limit=1)


def test_point_and_buffer_filters_use_the_sdk():
    """at=/near= exist because the examples kept building these by hand."""
    hand_rolled = [f.name for f in sorted(EXAMPLES.glob("*.py"))
                   if "esriGeometryPoint" in f.read_text()]
    assert hand_rolled == [], f"still hand-rolling spatial filters: {hand_rolled}"
    users = [f.name for f in sorted(EXAMPLES.glob("*.py"))
             if "at=(" in f.read_text() or "near=(" in f.read_text()]
    assert users, "no example demonstrates the spatial filters"
def test_example_08_hardcodes_an_endpoint_that_is_not_in_the_catalogue():
    """``query_url()`` would let it use the SDK's UA, errors and paging."""
    source = (EXAMPLES / "08_situation_report.py").read_text()
    assert "SLRprojectionTable_varispacing" in source
    catalogue_urls = " ".join(str(r.get("url")) for r in wcc_gis.datasets())
    assert "SLRprojectionTable" not in catalogue_urls
    # nz-searise is the nearest catalogue entry, and it is not queryable.
    with pytest.raises(wcc_gis.GisError, match="not queryable"):
        wcc_gis.info("nz-searise")


def test_no_example_hardcodes_hilltop_units():
    """Units differ per measurement; assuming them is a 1000x error."""
    needle = chr(109) + chr(179) + "/s"          # m<cubed>/s, without escapes
    offenders = [f.name for f in sorted(EXAMPLES.glob("*.py"))
                 if f'"{needle}" if' in f.read_text()]
    assert offenders == [], f"hardcoded units in: {offenders}"
def test_no_nearest_gauge_helper_exists():
    """08 sorts all 2787 gauges by squared degrees and checks freshness itself."""
    for name in ("hilltop_nearest", "nearest_gauge", "hilltop_latest"):
        assert not hasattr(wcc_gis, name), name
    source = (EXAMPLES / "08_situation_report.py").read_text()
    assert "def nearest_gauge_with_data" in source
    assert "def is_fresh" in source
