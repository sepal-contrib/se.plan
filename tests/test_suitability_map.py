"""The map shows kept land without a score as "No data", apart from removed land."""

from types import SimpleNamespace

import ee

from component import parameter as cp
from component.scripts.seplan import add_no_data_class
from component.widget.alert_state import Alert
from component.widget.seplan_legend import suitability_legend

LONGITUDE = ee.Image.pixelLonLat().select("longitude")


def _value_at(image: ee.Image, lon: float):
    return (
        image.rename("v")
        .reduceRegion(ee.Reducer.first(), ee.Geometry.Point(lon, 0.5), 100)
        .getInfo()["v"]
    )


def test_kept_land_without_score_is_no_data():
    kept = LONGITUDE.lt(2).selfMask()  # constraints remove lon >= 2
    scored = LONGITUDE.gte(1)  # no benefit/cost data at lon < 1
    index = ee.Image(3).updateMask(kept.unmask(0)).updateMask(scored)

    shown = add_no_data_class(index, kept)

    assert _value_at(shown, 0.5) == cp.MAP_NO_DATA_VALUE
    assert _value_at(shown, 1.5) == 3
    assert _value_at(shown, 2.5) == 0


def test_map_vis_adds_no_data_without_moving_suitability_colours():
    vis = cp.suitability_map_vis

    assert (vis["min"], vis["max"]) == (0, cp.MAP_NO_DATA_VALUE)
    assert vis["palette"][: cp.MAP_NO_DATA_VALUE] == cp.layer_vis["palette"]
    assert vis["palette"][cp.MAP_NO_DATA_VALUE] == cp.SUITABILITY_COLORS[7]


def test_legend_names_unsuitable_land_and_no_data():
    entries = {e.color: e.label for e in suitability_legend().items}

    assert entries == {
        cp.SUITABILITY_COLORS[6]: cp.SUITABILITY_LEVELS[6],
        cp.SUITABILITY_COLORS[7]: cp.SUITABILITY_LEVELS[7],
    }


async def test_dashboard_draws_the_final_map_with_no_data(monkeypatch):
    from component.tile import dashboard_components
    from component.tile.dashboard_components import MapComputeComponent

    async def full_coverage(*_):
        return None

    monkeypatch.setattr(dashboard_components, "check_coverage_async", full_coverage)
    drawn = []

    async def get_map_id_async(image, vis):
        drawn.append((image, vis))

    async def get_info_async(_):
        return [[0, 0], [1, 0], [1, 1]]

    seplan = SimpleNamespace(
        get_benefit_index=lambda clip: "benefit",
        get_benefit_cost_index=lambda clip: ee.Image(0),
        get_suitability_map=lambda: "final map",
    )
    component = SimpleNamespace(
        map_=SimpleNamespace(clean_map=lambda: None),
        recipe=SimpleNamespace(
            seplan=seplan,
            seplan_aoi=SimpleNamespace(
                feature_collection=ee.FeatureCollection(ee.Geometry.Point(0, 0))
            ),
        ),
        gee_interface=SimpleNamespace(
            get_map_id_async=get_map_id_async, get_info_async=get_info_async
        ),
    )

    await MapComputeComponent._get_maps(component)

    assert drawn[-1] == ("final map", cp.suitability_map_vis)


async def test_scenario_maps_draw_the_final_map_with_no_data(monkeypatch):
    from component.widget import scenarios_dialog
    from component.widget.scenarios_dialog import CompareScenariosDialog

    async def full_coverage(*_):
        return None

    monkeypatch.setattr(scenarios_dialog, "check_coverage_async", full_coverage)
    drawn = []

    async def get_map_id_async(image, vis):
        drawn.append((image, vis))

    async def get_info_async(_):
        return [[0, 0], [1, 0], [1, 1]]

    recipe = SimpleNamespace(
        seplan=SimpleNamespace(get_suitability_map=lambda: "final map"),
        seplan_aoi=SimpleNamespace(
            feature_collection=ee.FeatureCollection(ee.Geometry.Point(0, 0))
        ),
    )
    dialog = SimpleNamespace(
        gee_interface=SimpleNamespace(
            get_map_id_async=get_map_id_async, get_info_async=get_info_async
        ),
        alert=Alert(),
    )

    await CompareScenariosDialog.get_maps(dialog, [recipe])

    assert drawn == [("final map", cp.suitability_map_vis)]
