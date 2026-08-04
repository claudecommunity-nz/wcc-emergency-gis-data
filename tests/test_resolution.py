"""Resolution correctness and catalogue integrity for wcc_gis.

The question these tests ask is narrow: *does the SDK point at the right
endpoint for every dataset, every time?*

Layout:

* ``TestCatalogueIntegrity``  - ids, lookup, search filters. No network.
* ``TestPrecedence``          - ``_layer_url`` precedence rules. No network.
* ``TestAutoResolution``      - single vs multi layer services. Network.
* ``TestActionableErrors``    - group and raster layers. Network.
* ``TestResolvedEndpointsAnswer`` - the researched endpoints really serve. Network.
* ``TestAgainstTheSite``      - SDK classification vs site/catalogue.json. Network.
* ``TestKnownBugs``           - confirmed defects, as strict xfails.

Every ``xfail(strict=True)`` in ``TestKnownBugs`` is a real, reproduced bug in
wcc_gis.py. They are strict so that fixing one turns the suite red until the
test is promoted. Nothing in wcc_gis.py has been modified.
"""

from __future__ import annotations

import pytest

import wcc_gis
from wcc_gis import GisError

WCC_DP = ("https://gis.wcc.govt.nz/arcgis/rest/services/DistrictPlanProposed"
          "/DistrictPlanProposed/MapServer")
NIWA_CSI = ("https://services3.arcgis.com/fp1tibNcN9mbExhG/arcgis/rest/services"
            "/NZ_Coastal_Sensitivity_Index_CSI_erosion/FeatureServer")
NIWA_COAST = "https://gis.niwa.co.nz/server/rest/services/COAST"
GW = "https://mapping1.gw.govt.nz/arcgis/rest/services"

#: WGS84 envelope that must contain anything in the Wellington region.
NZ_BOX = (165.0, -48.5, 180.0, -33.5)


@pytest.fixture(autouse=True, scope="module")
def _memoise_http(http_cache):
    """Every request in this module goes through the session cache exactly once."""
    return http_cache


# ==========================================================================
# catalogue integrity
# ==========================================================================

class TestCatalogueIntegrity:

    def test_ids_are_unique(self, records):
        seen = [r["id"] for r in records]
        duplicates = {i for i in seen if seen.count(i) > 1}
        assert not duplicates, f"duplicate dataset ids: {sorted(duplicates)}"

    def test_every_id_resolves_through_get(self, records):
        for record in records:
            assert wcc_gis.get(record["id"])["id"] == record["id"]

    def test_ids_matches_the_records(self, records):
        assert wcc_gis.ids() == [r["id"] for r in records]

    def test_every_id_has_a_display_name(self, records):
        for record in records:
            label = wcc_gis.name(record["id"])
            assert isinstance(label, str) and label.strip()

    def test_ids_are_url_safe_slugs(self, records):
        bad = [r["id"] for r in records
               if not r["id"].replace("-", "").replace(".", "").isalnum()
               or r["id"] != r["id"].lower()]
        assert not bad, f"ids that are not lowercase slugs: {bad}"

    @pytest.mark.parametrize("needle, expected", [
        ("footpath", "footpaths"),
        ("tsunami", "tsunami-evacuation-zones"),
        ("earthquake-prone-building", "earthquake-prone-buildings"),
        ("climate-hot", "climate-hot-days"),
    ])
    def test_unknown_id_suggests_a_near_match(self, needle, expected):
        with pytest.raises(GisError) as caught:
            wcc_gis.get(needle)
        message = str(caught.value)
        assert "Did you mean" in message
        assert expected in message

    def test_unknown_id_with_no_near_match_points_at_search(self):
        with pytest.raises(GisError) as caught:
            wcc_gis.get("no-such-dataset-anywhere")
        assert "wcc_gis.search" in str(caught.value)

    # -- search filters ---------------------------------------------------

    def test_search_with_no_arguments_returns_everything(self, records):
        assert len(wcc_gis.search()) == len(records)

    @pytest.mark.parametrize("kwargs", [
        {"scope": "wcc"},
        {"scope": "regional"},
        {"scope": "national"},
        {"theme": "earthquake"},
        {"theme": "coastal_inundation"},
        {"queryable": True},
        {"queryable": False},
    ])
    def test_single_filters_partition_correctly(self, kwargs, records):
        hits = wcc_gis.search(**kwargs)
        key, want = next(iter(kwargs.items()))

        def matches(record):
            if key == "queryable":
                return wcc_gis._is_queryable(record) is want
            return record.get(key) == want

        assert all(matches(r) for r in hits)
        # and nothing that should have matched was dropped
        assert len(hits) == sum(1 for r in records if matches(r))

    def test_scope_counts_match_the_catalogue_header(self, catalogue):
        # The scope counts cover the spreadsheet's blocks; promoted datasets
        # are counted separately and would otherwise inflate them.
        sheet = [r for r in wcc_gis.datasets() if r.get("from_spreadsheet")]
        for scope, expected in catalogue["counts"].items():
            if scope in ("total", "from_spreadsheet", "promoted"):
                continue
            actual = len([r for r in sheet if r["scope"] == scope])
            assert actual == expected, scope

    def test_queryable_true_and_false_partition_the_catalogue(self, records):
        yes = {r["id"] for r in wcc_gis.search(queryable=True)}
        no = {r["id"] for r in wcc_gis.search(queryable=False)}
        assert yes & no == set()
        assert yes | no == {r["id"] for r in records}

    def test_filters_compose(self):
        wcc_quake = wcc_gis.ids(scope="wcc", theme="earthquake")
        assert wcc_quake
        assert set(wcc_quake) <= set(wcc_gis.ids(scope="wcc"))
        assert set(wcc_quake) <= set(wcc_gis.ids(theme="earthquake"))
        assert set(wcc_quake) == set(wcc_gis.ids(scope="wcc")) & set(
            wcc_gis.ids(theme="earthquake"))

    def test_text_search_composes_with_filters(self):
        text_only = set(wcc_gis.ids(text="tsunami"))
        composed = set(wcc_gis.ids(text="tsunami", scope="wcc"))
        assert composed
        assert composed < text_only
        assert composed <= set(wcc_gis.ids(scope="wcc"))

    def test_text_search_is_case_insensitive(self):
        assert wcc_gis.ids(text="TSUNAMI") == wcc_gis.ids(text="tsunami")

    def test_text_search_matches_id_name_and_prepared_by(self):
        assert "tsunami-hazard-overlay" in wcc_gis.ids(text="tsunami-hazard")
        assert "active-faults" in wcc_gis.ids(text="Active Faults")
        assert wcc_gis.ids(text="NIWA")  # prepared_by is in the haystack

    def test_ids_is_search_projected_to_ids(self):
        for kwargs in ({"scope": "wcc"}, {"theme": "earthquake"}, {"queryable": True}):
            assert wcc_gis.ids(**kwargs) == [r["id"] for r in wcc_gis.search(**kwargs)]


# ==========================================================================
# _layer_url precedence - all offline (these datasets carry an explicit layer)
# ==========================================================================

#: (dataset id, expected fully-qualified layer URL, why).
DIRECT_RESOLUTION = [
    # sheet URL already names a layer and there is no researched override
    ("coastal-inundation-medium", f"{WCC_DP}/39", "sheet url, layer in the path"),
    ("tsunami-hazard-overlay", f"{WCC_DP}/41", "sheet url, group layer id"),
    ("fault-hazard-overlay", f"{WCC_DP}/45", "sheet url, group layer id"),
    ("footpaths", "https://gis.wcc.govt.nz/arcgis/rest/services/Transportation/"
                  "Roads/MapServer/2", "sheet url"),
    # researched endpoint must beat the spreadsheet
    ("coastal-hinterland", f"{NIWA_CSI}/0", "sheet links an EMPTY niwa MapServer"),
    ("coastal-erosion-index", f"{NIWA_CSI}/0", "sheet links a Hub html page"),
    ("beach-exposure", f"{NIWA_COAST}/NZ_Coastal_classification_Beach_exposure"
                       "/MapServer/0", "sheet links a Hub html page"),
    ("coastal-landform", f"{NIWA_COAST}/NZ_Coastal_classification_Coastal_landform_type"
                         "/MapServer/0", "sheet links a Hub html page"),
    ("coastal-inundation-index", f"{NIWA_COAST}/Coastal_Sensitivity_Index_Inundation"
                                 "/MapServer/0", "sheet links a dead Hub page"),
    ("soil-classification-regional", f"{GW}/GW/The_Region_P/MapServer/45",
     "sheet had no link at all"),
    ("river-levels-viewer", "https://mapping.gw.govt.nz/arcgis/rest/services/GW/"
                            "River_flows_P_2023/MapServer/0", "sheet links a viewer app"),
    ("rainfall-observations", "https://mapping.gw.govt.nz/arcgis/rest/services/"
                              "Rainfall/MapServer/2", "sheet links one static graph"),
]


class TestPrecedence:

    @pytest.mark.parametrize("dataset, expected, why",
                             DIRECT_RESOLUTION, ids=[d[0] for d in DIRECT_RESOLUTION])
    def test_layer_url_resolves_without_network(self, dataset, expected, why):
        assert wcc_gis._layer_url(dataset) == expected, why

    @pytest.mark.parametrize("dataset", [
        "coastal-hinterland", "coastal-erosion-index", "beach-exposure",
        "coastal-landform", "coastal-inundation-index",
        "soil-classification-regional", "river-levels-viewer",
        "rainfall-observations",
    ])
    def test_researched_endpoint_beats_the_spreadsheet_url(self, dataset, resolved):
        """The sheet's link is the broken one; the researched endpoint must win."""
        record = wcc_gis.get(dataset)
        got = wcc_gis._layer_url(dataset)
        assert got.startswith(resolved[dataset]["endpoint"].rstrip("/"))
        if record.get("url"):
            assert not got.startswith(record["url"].rstrip("/")), (
                f"{dataset} resolved to the spreadsheet URL, not the researched one")

    def test_coastal_hinterland_avoids_the_empty_niwa_service(self, resolved):
        """The named example: sheet points at a MapServer publishing zero layers."""
        empty = resolved["coastal-hinterland"]["empty_service"]
        got = wcc_gis._layer_url("coastal-hinterland")
        assert empty in wcc_gis.get("coastal-hinterland")["url"]
        assert empty not in got
        assert got == f"{NIWA_CSI}/0"

    @pytest.mark.network
    def test_the_spreadsheet_url_really_is_the_broken_one(self, resolved):
        """Why the override exists: the sheet's NIWA MapServer publishes nothing.

        NIWA 403s some user agents and answers bursts with a spurious 499
        "Token Required"; the conftest fetch retries before believing either.
        """
        empty = resolved["coastal-hinterland"]["empty_service"]
        payload = wcc_gis._fetch_json(empty, {"f": "json"})
        assert payload.get("layers") == [], (
            "the spreadsheet endpoint now publishes layers - re-check the override")
        assert wcc_gis._sole_layer(empty) is None

    #: (dataset, explicit layer, expected URL)
    OVERRIDES = [
        ("tsunami-hazard-overlay", 42, f"{WCC_DP}/42"),
        ("tsunami-hazard-overlay", 43, f"{WCC_DP}/43"),
        ("tsunami-hazard-overlay", 44, f"{WCC_DP}/44"),
        ("fault-hazard-overlay", 49, f"{WCC_DP}/49"),
        ("coastal-inundation-medium", 40, f"{WCC_DP}/40"),
        ("coastal-hinterland", 3, f"{NIWA_CSI}/3"),
        ("rainfall-observations", 1, "https://mapping.gw.govt.nz/arcgis/rest/"
                                     "services/Rainfall/MapServer/1"),
    ]

    @pytest.mark.parametrize("dataset, layer, expected", OVERRIDES,
                             ids=[f"{d}-{n}" for d, n, _ in OVERRIDES])
    def test_explicit_layer_overrides_the_catalogue(self, dataset, layer, expected):
        assert wcc_gis._layer_url(dataset, layer=layer) == expected

    def test_layer_zero_is_not_treated_as_absent(self):
        """``layer=0`` is falsy; it must still override, not fall through."""
        assert wcc_gis._layer_url("coastal-inundation-medium", layer=0) == f"{WCC_DP}/0"
        assert wcc_gis._layer_url("tsunami-hazard-overlay", layer=0) == f"{WCC_DP}/0"

    def test_override_replaces_rather_than_appends_the_layer_segment(self):
        got = wcc_gis._layer_url("tsunami-hazard-overlay", layer=44)
        assert got.count("/MapServer/") == 1
        assert not got.endswith("41/44")

    def test_every_resolution_ends_in_a_layer_id_or_raises(self, records):
        """No caller should ever be handed a service root as if it were a layer."""
        for record in records:
            try:
                url = wcc_gis._layer_url(record["id"])
            except GisError:
                continue
            assert url.rsplit("/", 1)[1].isdigit(), record["id"]

    #: datasets with no ArcGIS route at all - must fail with the research note
    NOT_QUERYABLE = ["flood-exposure-map", "riskscape-coastal", "nz-searise",
                     "groundwater-monitoring"]

    @pytest.mark.parametrize("dataset", NOT_QUERYABLE)
    def test_non_arcgis_datasets_raise_with_the_research_note(self, dataset, resolved):
        with pytest.raises(GisError) as caught:
            wcc_gis._layer_url(dataset)
        message = str(caught.value)
        assert f"{dataset} is not queryable" in message
        note = resolved[dataset]["note"]
        assert note[:60] in message, "the researched note should be surfaced"

    def test_non_queryable_set_is_exactly_the_four_known_ones(self, records):
        failing = []
        for record in records:
            try:
                wcc_gis._layer_url(record["id"])
            except GisError as exc:
                if "is not queryable" in str(exc):
                    failing.append(record["id"])
        assert sorted(failing) == sorted(self.NOT_QUERYABLE)


# ==========================================================================
# auto-resolution: one layer means no layer= needed; many means an error
# ==========================================================================

#: services publishing exactly one non-group layer
SOLE_LAYER = [
    ("earthquake-prone-buildings",
     "https://services1.arcgis.com/CPYspmTk3abe6d7i/arcgis/rest/services/"
     "MBIE_EPB_WCC_VW/FeatureServer/0"),
    ("transport-sensors",
     "https://gis.wcc.govt.nz/arcgis/rest/services/Transportation/"
     "Transport_Sensors/FeatureServer/0"),
]

#: services publishing several - the caller must be told which are available
MULTI_LAYER = [
    ("flood-depths", 16),
    ("flood-hazard-areas", 5),
    ("nzta-warnings", 2),
    ("shaking-layers", 6),
    ("sea-level-rise", 26),
    ("storm-surge", 5),
]


@pytest.mark.network
class TestAutoResolution:

    @pytest.mark.parametrize("dataset, expected", SOLE_LAYER,
                             ids=[d for d, _ in SOLE_LAYER])
    def test_single_layer_service_needs_no_layer_argument(self, dataset, expected):
        assert wcc_gis._layer_url(dataset) == expected

    @pytest.mark.parametrize("dataset, expected", SOLE_LAYER,
                             ids=[d for d, _ in SOLE_LAYER])
    def test_single_layer_service_is_queryable_end_to_end(self, dataset, expected):
        assert wcc_gis.count(dataset) > 0

    @pytest.mark.parametrize("dataset, n_layers", MULTI_LAYER,
                             ids=[d for d, _ in MULTI_LAYER])
    def test_multi_layer_service_raises_with_the_layer_list(self, dataset, n_layers):
        with pytest.raises(GisError) as caught:
            wcc_gis._layer_url(dataset)
        message = str(caught.value)
        assert "points at a whole service" in message
        assert "Pick one with layer=" in message
        assert message.count("layer=") >= min(n_layers, 25), (
            f"{dataset}: only {message.count('layer=') - 1} choices offered "
            f"of {n_layers}")

    @pytest.mark.parametrize("dataset, _n", MULTI_LAYER, ids=[d for d, _ in MULTI_LAYER])
    def test_multi_layer_error_is_not_a_bare_arcgis_failure(self, dataset, _n):
        with pytest.raises(GisError) as caught:
            wcc_gis.count(dataset)
        assert "ArcGIS error" not in str(caught.value)

    def test_sole_layer_ignores_group_layers_when_counting(self, service_layers):
        """A service whose only leaf sits under a group still auto-resolves.

        Conversely a service of N rasters under one group must NOT resolve.
        """
        root = f"{GW}/Hazards/Storm_Surge/MapServer"
        types = [lyr.get("type") for lyr in service_layers[root].values()]
        assert types.count("Group Layer") == 1 and types.count("Raster Layer") == 4
        assert wcc_gis._sole_layer(root) is None


# ==========================================================================
# actionable errors for the two things you cannot query
# ==========================================================================

#: (dataset, group layer id, child ids)
GROUP_LAYERS = [
    ("tsunami-hazard-overlay", 41, [42, 43, 44]),
    ("fault-hazard-overlay", 45, [46, 47, 48, 49]),
]

#: (dataset, layer argument, layer id that should appear in the export hint)
RASTERS = [
    ("slope-degrees", None, 0),
    ("slope-over-25", None, 0),
    ("sea-level-rise", 1, 1),
    ("storm-surge", 4, 4),
    ("climate-hot-days", 82, 82),
]


@pytest.mark.network
class TestActionableErrors:

    @pytest.mark.parametrize("dataset, group_id, children", GROUP_LAYERS,
                             ids=[d for d, _, _ in GROUP_LAYERS])
    def test_group_layer_names_its_children(self, dataset, group_id, children):
        with pytest.raises(GisError) as caught:
            wcc_gis.count(dataset)
        message = str(caught.value)
        assert "is a group layer" in message
        assert "ArcGIS error" not in message, "leaked a bare ArcGIS failure"
        for child in children:
            assert str(child) in message, f"child {child} missing from the advice"
        assert f"layer={children[0]}" in message, "no copy-pasteable next step"

    @pytest.mark.parametrize("dataset, group_id, children", GROUP_LAYERS,
                             ids=[d for d, _, _ in GROUP_LAYERS])
    def test_sublayers_lists_the_same_children(self, dataset, group_id, children):
        assert [s["id"] for s in wcc_gis.sublayers(dataset)] == children

    @pytest.mark.parametrize("dataset, children", [
        ("tsunami-hazard-overlay", [42, 43, 44]),
    ])
    def test_group_children_are_queryable_via_layer(self, dataset, children):
        for child in children:
            rows = wcc_gis.features(dataset, layer=child, limit=2)
            assert rows, f"{dataset} layer={child} returned nothing"
            for row in rows:
                assert row["lng"] is not None and row["lat"] is not None
                assert NZ_BOX[0] < row["lng"] < NZ_BOX[2]
                assert NZ_BOX[1] < row["lat"] < NZ_BOX[3]

    def test_climate_group_layer_is_actionable(self, site_catalogue):
        with pytest.raises(GisError) as caught:
            wcc_gis.count("climate-hot-days")
        message = str(caught.value)
        assert "is a group layer" in message
        assert "ArcGIS error" not in message
        for child in site_catalogue["climate-hot-days"]["children"]:
            assert str(child["id"]) in message

    @pytest.mark.parametrize("dataset, layer, shown", RASTERS,
                             ids=[f"{d}-{l}" for d, l, _ in RASTERS])
    def test_raster_layers_point_at_export(self, dataset, layer, shown):
        with pytest.raises(GisError) as caught:
            wcc_gis.count(dataset, layer=layer)
        message = str(caught.value)
        assert "raster layer" in message
        # The message hands over a callable helper rather than a raw URL.
        assert "image_url" in message
        # image_url() builds the export request, so the message names the
        # helper and the layer rather than pasting a URL together by hand.
        if shown is not None:
            assert f"layer={shown}" in message, "the hint names the wrong layer"
        assert "None" not in message.split("image_url")[-1]

    @pytest.mark.parametrize("dataset", ["flood-exposure-map", "groundwater-monitoring"])
    def test_alternate_route_is_named_in_the_error(self, dataset):
        with pytest.raises(GisError) as caught:
            wcc_gis.count(dataset)
        assert "not queryable" in str(caught.value)


# ==========================================================================
# every resolved endpoint really answers
# ==========================================================================

#: (dataset, lower bound on feature count) - the numbers the research recorded
RESOLVED_LIVE = [
    ("coastal-hinterland", 1811),
    ("coastal-erosion-index", 1811),
    ("beach-exposure", 1790),
    ("coastal-landform", 1),
    ("coastal-inundation-index", 1),
    ("soil-classification-regional", 4719),
    ("river-levels-viewer", 47),
    ("rainfall-observations", 1),
]


@pytest.mark.network
class TestResolvedEndpointsAnswer:

    @pytest.mark.parametrize("dataset, at_least", RESOLVED_LIVE,
                             ids=[d for d, _ in RESOLVED_LIVE])
    def test_count_matches_the_researched_figure(self, dataset, at_least):
        assert wcc_gis.count(dataset) >= at_least

    def test_hinterland_really_is_a_column_on_the_csi_layer(self):
        """The whole point of the coastal-hinterland override."""
        names = {f.upper() for f in wcc_gis.fields("coastal-hinterland")}
        assert "HINTERLAND" in names

    def test_geometry_comes_back_as_wgs84(self):
        for dataset in ("tsunami-evacuation-zones", "river-levels-viewer",
                        "earthquake-prone-buildings"):
            rows = wcc_gis.features(dataset, limit=2)
            assert rows
            for row in rows:
                assert NZ_BOX[0] < row["lng"] < NZ_BOX[2], (dataset, row["lng"])
                assert NZ_BOX[1] < row["lat"] < NZ_BOX[3], (dataset, row["lat"])


# ==========================================================================
# the site build script as an independent oracle
# ==========================================================================

@pytest.mark.network
class TestAgainstTheSite:
    """scripts/build_site_data.py computes the same classification independently.

    Any disagreement about the resolved endpoint, the layer id, or whether a
    dataset is queryable / raster / group is a bug in one of the two.
    """

    def test_site_covers_every_catalogue_dataset(self, records, site_catalogue):
        missing = [r["id"] for r in records if r["id"] not in site_catalogue]
        assert not missing

    def test_resolution_agrees_with_the_site(self, records, site_catalogue):
        disagreements = []
        for record in records:
            ident = record["id"]
            site = site_catalogue[ident]
            try:
                url = wcc_gis._layer_url(ident)
            except GisError as exc:
                if "is not queryable" in str(exc):
                    if site["queryUrl"]:
                        disagreements.append(
                            f"{ident}: SDK says not queryable, site has {site['queryUrl']}")
                else:  # whole service - the site must also demand a choice
                    if not (site["defaultLayer"] is None and site["needsLayerChoice"]):
                        disagreements.append(
                            f"{ident}: SDK demands layer=, site says "
                            f"defaultLayer={site['defaultLayer']}")
                continue
            root, layer_id = url.rsplit("/", 1)
            if root != site["serviceRoot"]:
                disagreements.append(
                    f"{ident}: SDK root {root} != site root {site['serviceRoot']}")
            if site["defaultLayer"] is not None and site["defaultLayer"] != int(layer_id):
                disagreements.append(
                    f"{ident}: SDK layer {layer_id} != site layer {site['defaultLayer']}")
        assert not disagreements, "\n".join(disagreements)

    def test_layer_type_classification_agrees_with_the_site(
            self, records, site_catalogue, service_layers):
        disagreements = []
        for record in records:
            ident = record["id"]
            site = site_catalogue[ident]
            try:
                url = wcc_gis._layer_url(ident)
            except GisError:
                continue
            root, layer_id = url.rsplit("/", 1)
            meta = service_layers.get(root, {}).get(int(layer_id))
            if meta is None:
                disagreements.append(f"{ident}: {url} is not a layer of {root}")
                continue
            kind = meta.get("type")
            if kind == "Group Layer" and not site["isGroup"]:
                disagreements.append(f"{ident}: group per SDK, isGroup={site['isGroup']}")
            if kind == "Raster Layer" and not site["rasterOnly"]:
                disagreements.append(f"{ident}: raster per SDK, rasterOnly=False")
            if kind == "Raster Layer" and site["featureQueryable"]:
                disagreements.append(f"{ident}: raster per SDK, featureQueryable=True")
            if kind == "Feature Layer":
                if not site["featureQueryable"]:
                    disagreements.append(
                        f"{ident}: feature layer per SDK, featureQueryable="
                        f"{site['featureQueryable']}")
                if site["rasterOnly"]:
                    disagreements.append(f"{ident}: feature layer per SDK, rasterOnly=True")
        assert not disagreements, "\n".join(disagreements)

    def test_sdk_resolves_a_real_layer_for_every_dataset_it_claims(
            self, records, service_layers):
        """No resolution may point at a layer id the service does not publish."""
        phantom = []
        for record in records:
            try:
                url = wcc_gis._layer_url(record["id"])
            except GisError:
                continue
            root, layer_id = url.rsplit("/", 1)
            if int(layer_id) not in service_layers.get(root, {}):
                phantom.append(f"{record['id']} -> {url}")
        assert not phantom, "\n".join(phantom)


# ==========================================================================
# confirmed defects
# ==========================================================================

class TestKnownBugs:
    """Each of these reproduces a real bug in wcc_gis.py. Strict xfail: when the
    SDK is fixed the test starts passing and pytest reports XPASS as a failure,
    which is the signal to delete the marker."""

    @pytest.mark.network
    @pytest.mark.parametrize("dataset, layer", [
        ("tsunami-hazard-overlay", 41),   # the group's own id, from the catalogue
        ("sea-level-rise", 0),            # the id the SDK's own error recommends
        ("storm-surge", 0),
    ])
    def test_explicit_layer_on_a_group_is_still_actionable(self, dataset, layer):
        with pytest.raises(GisError) as caught:
            wcc_gis.count(dataset, layer=layer)
        message = str(caught.value)
        assert "ArcGIS error 400" not in message
        assert "group layer" in message.lower()

    @pytest.mark.network
    @pytest.mark.parametrize("dataset", [
        "beach-exposure", "coastal-erosion-index", "coastal-inundation-index",
        "coastal-landform", "river-levels-viewer", "rainfall-observations",
        "soil-classification-regional",
    ])
    def test_researched_datasets_are_listed_as_queryable(self, dataset):
        assert wcc_gis.count(dataset) > 0          # it demonstrably queries
        assert dataset in wcc_gis.ids(queryable=True)

    def test_queryable_true_means_feature_queryable(self, site_catalogue):
        claimed = wcc_gis.ids(queryable=True)
        liars = [i for i in claimed if not site_catalogue[i]["featureQueryable"]]
        assert not liars, f"{len(liars)} not actually queryable: {liars[:5]}"

    @pytest.mark.network
    def test_layer_list_is_not_silently_truncated(self, service_layers):
        root = f"{GW}/Hazards/Sea_Level_Rise/MapServer"
        published = sorted(service_layers[root])
        assert len(published) == 26
        with pytest.raises(GisError) as caught:
            wcc_gis._layer_url("sea-level-rise")
        message = str(caught.value)
        missing = [i for i in published if f"layer={i} " not in message
                   and f"layer={i}\n" not in message]
        assert not missing, f"layers omitted from the advice: {missing}"

    @pytest.mark.network
    def test_count_does_not_repeat_requests(self, http_cache):
        http_cache.reset_counter()
        wcc_gis.count("transport-sensors")
        assert len(http_cache.calls) == len(set(http_cache.calls)), http_cache.calls

    @pytest.mark.network
    @pytest.mark.parametrize("dataset, actual", [
        ("earthquake-prone-buildings", 0),
        ("transport-sensors", 0),
        ("rainfall-observations", 2),
        ("soil-classification-regional", 45),
    ])
    def test_info_reports_the_layer_that_answered(self, dataset, actual):
        assert wcc_gis.info(dataset)["layer"] == actual

    @pytest.mark.parametrize("typo, expected", [
        ("tsunami-hazrd-overlay", "tsunami-hazard-overlay"),
        ("footpahts", "footpaths"),
        ("earthquake_prone_buildings", "earthquake-prone-buildings"),
    ])
    def test_did_you_mean_survives_a_typo(self, typo, expected):
        with pytest.raises(GisError) as caught:
            wcc_gis.get(typo)
        assert expected in str(caught.value)

    def test_ids_accepts_free_text_positionally_like_search(self):
        assert wcc_gis.ids("tsunami") == [r["id"] for r in wcc_gis.search("tsunami")]

    @pytest.mark.network
    @pytest.mark.parametrize("dataset", ["sea-level-rise", "flood-hazard-areas",
                                         "shaking-layers"])
    def test_sublayers_lists_children_of_a_service_root(self, dataset):
        assert len(wcc_gis.sublayers(dataset)) > 1
