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

    assert result == {"west": 0, "full": 1}


def test_coverage_checks_the_whole_area_without_sites():
    layers = [(WEST_ONLY, "west", "West"), (NOWHERE, "nowhere", "Nowhere")]

    result = get_layers_coverage(layers, AOI, sites=None).getInfo()

    assert result == {"west": 1, "nowhere": 0}


def test_coverage_is_unknown_when_the_area_has_no_site():
    no_sites = ee.Image.constant(1).clip(ee.Geometry.Rectangle([50, 50, 51, 51]))

    result = get_layers_coverage([(FULL, "full", "Full")], AOI, no_sites).getInfo()

    assert result == {"full": None}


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

    await check_coverage_async(GEE, seplan)


async def test_check_names_only_the_sites_layer_when_it_has_no_data():
    seplan = _seplan(
        [(FULL, "carbon", "Carbon")],
        sites_layer=(NOWHERE, "treecover_with_potential", "Trees"),
    )

    with pytest.raises(ValueError, match="Trees") as error:
        await check_coverage_async(GEE, seplan)

    assert "Carbon" not in str(error.value)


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


async def test_compute_checks_coverage_before_it_clears_the_map(monkeypatch):
    from component.tile import dashboard_components
    from component.tile.dashboard_components import MapComputeComponent

    cleaned = []
    monkeypatch.setattr(dashboard_components, "check_coverage_async", _stop)
    seplan = SimpleNamespace(
        get_benefit_index=lambda clip: ee.Image(1),
        get_benefit_cost_index=lambda clip: ee.Image(1),
        get_suitability_map=lambda: ee.Image(1),
    )
    component = SimpleNamespace(
        map_=SimpleNamespace(clean_map=lambda: cleaned.append(True)),
        recipe=SimpleNamespace(
            seplan=seplan, seplan_aoi=SimpleNamespace(feature_collection=AOI)
        ),
        gee_interface=None,
    )

    with pytest.raises(_Stop):
        await MapComputeComponent._get_maps(component)

    assert cleaned == []


async def test_statistics_check_coverage_first(monkeypatch):
    monkeypatch.setattr(statistics, "check_coverage_async", _stop)
    recipe = SimpleNamespace(seplan=None, recipe_session_path="recipe.json")

    with pytest.raises(_Stop):
        await statistics.get_summary_statistics_async(None, recipe)


async def test_index_export_checks_coverage(monkeypatch, tmp_path):
    from component.widget import export_dialog
    from component.widget.export_dialog import ExportMapDialog

    monkeypatch.setattr(export_dialog, "check_coverage_async", _stop)
    dialog = SimpleNamespace(
        recipe=SimpleNamespace(
            seplan=SimpleNamespace(aoi_model=SimpleNamespace(feature_collection=AOI)),
            recipe_session_path=str(tmp_path / "recipe.json"),
            gee_interface=None,
        ),
        w_asset=SimpleNamespace(v_model=["index", "constraint_index"]),
        get_ee_image=lambda *_: ee.Image(1),
    )

    with pytest.raises(_Stop):
        await ExportMapDialog._export(dialog)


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
