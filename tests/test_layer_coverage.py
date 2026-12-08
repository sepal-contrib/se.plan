"""Compute stops when a layer that feeds the index has no data over the area."""

from types import SimpleNamespace

import ee
import pytest

from component.message import cm
from component.scripts import statistics
from component.scripts.statistics import check_coverage_async, get_layers_coverage

AOI = ee.FeatureCollection(ee.Geometry.Rectangle([0, 0, 2, 2]))
WEST = ee.Geometry.Rectangle([0, 0, 1, 2])
# off the west edge: clip() gives the pixels on that edge a fractional mask
EAST_SITES = ee.Image.pixelLonLat().select("longitude").gt(1.1).selfMask()
FULL = ee.Image.constant(1)
WEST_ONLY = ee.Image.constant(1).clip(WEST)
NOWHERE = ee.Image.constant(1).clip(ee.Geometry.Rectangle([50, 50, 51, 51]))


def test_coverage_flags_a_layer_without_data_on_the_sites():
    layers = [(WEST_ONLY, "west", "West"), (FULL, "full", "Full")]

    result = get_layers_coverage(layers, AOI, EAST_SITES).getInfo()

    assert result["layers"] == {"west": 0, "full": 1}


def test_coverage_gives_the_share_of_the_area_without_sites():
    layers = [(WEST_ONLY, "west", "West"), (NOWHERE, "nowhere", "Nowhere")]

    result = get_layers_coverage(layers, AOI, sites=None).getInfo()

    assert result["layers"]["west"] == pytest.approx(0.5, abs=0.02)
    assert result["layers"]["nowhere"] == 0


def test_coverage_gives_the_share_with_data_in_every_layer():
    east_only = ee.Image.constant(1).clip(ee.Geometry.Rectangle([1.1, 0, 2, 2]))
    layers = [(WEST_ONLY, "west", "West"), (east_only, "east", "East")]

    result = get_layers_coverage(layers, AOI, sites=None).getInfo()

    assert result["all"] == 0


def test_coverage_is_unknown_when_the_area_has_no_site():
    no_sites = ee.Image.constant(1).clip(ee.Geometry.Rectangle([50, 50, 51, 51]))

    result = get_layers_coverage([(FULL, "full", "Full")], AOI, no_sites).getInfo()

    assert result["layers"] == {"full": None}


def _seplan(index_layers, sites_layer=(FULL, "treecover_with_potential", "Trees")):
    sites_image = sites_layer[0].gt(0).selfMask()
    return SimpleNamespace(
        aoi_model=SimpleNamespace(feature_collection=AOI),
        get_index_layers=lambda: index_layers,
        get_sites_layers=lambda: [sites_layer],
        get_restoration_sites=lambda: sites_image,
    )


async def _get_info_async(obj):
    return obj.getInfo()


GEE = SimpleNamespace(get_info_async=_get_info_async)


async def test_check_names_the_layers_without_data():
    seplan = _seplan(
        [
            (FULL, "carbon", "Carbon"),
            (NOWHERE, "opportunity_cost", "Opportunity cost"),
            (NOWHERE, "implementation_cost", "Implementation cost"),
        ]
    )

    expected = cm.compute.error.no_coverage.format(
        "Opportunity cost, Implementation cost"
    )
    with pytest.raises(ValueError) as error:
        await check_coverage_async(GEE, seplan)

    assert str(error.value) == expected


async def test_check_passes_a_layer_with_partial_data():
    seplan = _seplan([(WEST_ONLY, "west", "West"), (FULL, "full", "Full")])

    assert await check_coverage_async(GEE, seplan) is None


async def test_check_warns_about_a_layer_without_data_on_most_sites():
    # a border strip: data on a quarter of the sites only
    east_tip = ee.Image.constant(1).clip(ee.Geometry.Rectangle([1.5, 0, 2, 2]))
    seplan = _seplan([(east_tip, "east_tip", "East tip"), (FULL, "full", "Full")])

    warning = await check_coverage_async(GEE, seplan)

    assert warning == cm.compute.warning.sparse_coverage.format("East tip (75%)")


async def test_check_stops_when_no_site_has_data_in_every_layer():
    east_only = ee.Image.constant(1).clip(ee.Geometry.Rectangle([1.1, 0, 2, 2]))
    seplan = _seplan([(WEST_ONLY, "west", "West"), (east_only, "east", "East")])

    with pytest.raises(ValueError, match=cm.compute.error.no_common_coverage):
        await check_coverage_async(GEE, seplan)


async def test_check_does_not_stop_on_a_strip_finer_than_the_coarse_grid():
    # the layers overlap on a 330 m strip that falls between two 1 km cell centres
    lon = ee.Image.pixelLonLat().select("longitude")
    west = FULL.updateMask(lon.lt(1.006))
    east = FULL.updateMask(lon.gt(1.003))
    layers = [(west, "west", "West"), (east, "east", "East")]
    assert get_layers_coverage(layers, AOI, None).getInfo()["all"] == 0

    await check_coverage_async(GEE, _seplan(layers))


async def test_check_names_only_the_sites_layer_when_it_has_no_data():
    seplan = _seplan(
        [(FULL, "carbon", "Carbon")],
        sites_layer=(NOWHERE, "treecover_with_potential", "Trees"),
    )

    with pytest.raises(ValueError) as error:
        await check_coverage_async(GEE, seplan)

    assert str(error.value) == cm.compute.error.no_sites_coverage.format("Trees")


def test_seplan_coverage_layers_split_index_and_sites():
    from component.model import BenefitModel, ConstraintModel, CostModel
    from component.scripts.seplan import Seplan

    benefits, costs = BenefitModel(), CostModel()
    seplan = Seplan(None, benefits, ConstraintModel(), costs)

    index_ids = [layer_id for _, layer_id, _ in seplan.get_index_layers()]
    sites_ids = [layer_id for _, layer_id, _ in seplan.get_sites_layers()]

    assert index_ids == list(benefits.ids) + list(costs.ids)
    assert sites_ids == ["treecover_with_potential"]


class _Stop(Exception):
    pass


async def _stop(*_):
    raise _Stop


class _Past(Exception):
    """Raised by a step after the coverage check."""


async def _warn(*_):
    return "warning"


def _compute_component(cleaned):
    seplan = SimpleNamespace(
        get_benefit_index=lambda clip: ee.Image(1),
        get_benefit_cost_index=lambda clip: ee.Image(1),
        get_suitability_map=lambda: ee.Image(1),
    )

    async def get_map_id_async(*_):
        return {}

    async def get_info_async(_):
        return [[0, 0], [1, 0], [1, 1]]

    return SimpleNamespace(
        map_=SimpleNamespace(clean_map=lambda: cleaned.append(True)),
        recipe=SimpleNamespace(
            seplan=seplan, seplan_aoi=SimpleNamespace(feature_collection=AOI)
        ),
        gee_interface=SimpleNamespace(
            get_map_id_async=get_map_id_async, get_info_async=get_info_async
        ),
    )


async def test_compute_checks_coverage_before_it_clears_the_map(monkeypatch):
    from component.tile import dashboard_components
    from component.tile.dashboard_components import MapComputeComponent

    cleaned = []
    monkeypatch.setattr(dashboard_components, "check_coverage_async", _stop)

    with pytest.raises(_Stop):
        await MapComputeComponent._get_maps(_compute_component(cleaned))

    assert cleaned == []


async def test_compute_returns_the_coverage_warning(monkeypatch):
    from component.tile import dashboard_components
    from component.tile.dashboard_components import MapComputeComponent

    monkeypatch.setattr(dashboard_components, "check_coverage_async", _warn)

    *_, warning = await MapComputeComponent._get_maps(_compute_component([]))

    assert warning == "warning"


async def test_statistics_check_coverage_after_validation(monkeypatch):
    monkeypatch.setattr(statistics, "check_coverage_async", _stop)

    def no_weight():
        raise ValueError(cm.map.error.no_weight)

    invalid = SimpleNamespace(get_constraint_index=no_weight)
    valid = SimpleNamespace(get_constraint_index=lambda: ee.Image(1))

    with pytest.raises(ValueError, match=cm.map.error.no_weight):
        await statistics.get_summary_statistics_async(
            None, SimpleNamespace(seplan=invalid, recipe_session_path="r.json")
        )
    with pytest.raises(_Stop):
        await statistics.get_summary_statistics_async(
            None, SimpleNamespace(seplan=valid, recipe_session_path="r.json")
        )


def _export_dialog(tmp_path, monkeypatch, index_id, check):
    from component.widget import export_dialog

    def past(*_):
        raise _Past

    monkeypatch.setattr(export_dialog, "check_coverage_async", check)
    monkeypatch.setattr(export_dialog, "get_ee_project_id", past)
    alerts = []
    return alerts, SimpleNamespace(
        recipe=SimpleNamespace(
            seplan=SimpleNamespace(aoi_model=SimpleNamespace(feature_collection=AOI)),
            recipe_session_path=str(tmp_path / "recipe.json"),
            gee_interface=None,
        ),
        w_asset=SimpleNamespace(v_model=["index", index_id]),
        w_scale=SimpleNamespace(v_model=1000),
        get_ee_image=lambda *_: ee.Image(1),
        alert=SimpleNamespace(add_msg=lambda *args: alerts.append(args)),
    )


async def test_export_checks_the_indexes_that_use_costs_and_sites(
    monkeypatch, tmp_path
):
    from component.widget.export_dialog import ExportMapDialog

    for index_id in ("benefit_cost_index", "constraint_index"):
        _, dialog = _export_dialog(tmp_path, monkeypatch, index_id, _stop)
        with pytest.raises(_Stop):
            await ExportMapDialog._export(dialog)

    _, dialog = _export_dialog(tmp_path, monkeypatch, "benefit_index", _stop)
    with pytest.raises(_Past):
        await ExportMapDialog._export(dialog)


async def test_export_shows_the_coverage_warning(monkeypatch, tmp_path):
    from component.widget.export_dialog import ExportMapDialog

    alerts, dialog = _export_dialog(tmp_path, monkeypatch, "constraint_index", _warn)

    with pytest.raises(_Past):
        await ExportMapDialog._export(dialog)

    assert alerts == [("warning", "warning")]


async def test_compare_maps_check_coverage(monkeypatch):
    from component.widget import scenarios_dialog
    from component.widget.scenarios_dialog import CompareScenariosDialog

    monkeypatch.setattr(scenarios_dialog, "check_coverage_async", _stop)
    recipe = SimpleNamespace(
        seplan=SimpleNamespace(get_suitability_map=lambda: ee.Image(1)),
        seplan_aoi=SimpleNamespace(feature_collection=AOI),
    )

    with pytest.raises(_Stop):
        await CompareScenariosDialog.get_maps(
            SimpleNamespace(gee_interface=None), [recipe]
        )


def test_right_panel_does_not_block_an_area_outside_lmic(empty_recipe):
    from component.tile.right_panel import get_right_panel_content

    map_ = SimpleNamespace(btn_custom_geom=None)
    _, content = get_right_panel_content(None, empty_recipe, None, map_, no_admin=True)
    empty_recipe.seplan_aoi.aoi_lmic_valid = False

    buttons = [
        btn
        for section in content
        for widget in section["content"]
        if widget is not None
        for btn in vars(widget).values()
        if btn.__class__.__name__ in ("TaskButton", "TextBtn")
    ]
    try:
        assert buttons
        assert not any(btn.disabled for btn in buttons)
    finally:
        empty_recipe.seplan_aoi.aoi_lmic_valid = True
