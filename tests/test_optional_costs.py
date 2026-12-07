"""Costs are optional: without a cost layer, the index ranks land by benefits."""

from types import SimpleNamespace

import ee
import pytest

from component.message import cm
from component.model import CostModel
from component.scripts.seplan import Seplan

LONGITUDE = ee.Image.pixelLonLat().select("longitude")
AOI = ee.FeatureCollection(ee.Geometry.Rectangle([0, 0, 2, 1]))
NO_COSTS = SimpleNamespace(assets=[], ids=[], names=[])
NO_CONSTRAINTS = SimpleNamespace(assets=[], ids=[], names=[])


def _value_at(image: ee.Image, lon: float):
    return (
        image.rename("v")
        .reduceRegion(ee.Reducer.first(), ee.Geometry.Point(lon, 0.5), 100)
        .getInfo()["v"]
    )


def _texts(widget):
    """All the text in an ipyvuetify widget tree."""
    if isinstance(widget, str):
        return [widget]
    return [t for child in getattr(widget, "children", []) for t in _texts(child)]


def test_index_without_costs_ranks_by_benefits():
    benefits = SimpleNamespace(
        assets=[LONGITUDE], ids=["east"], names=["East"], weights=[4], themes=["t"]
    )
    seplan = Seplan(
        SimpleNamespace(feature_collection=AOI), benefits, NO_CONSTRAINTS, NO_COSTS
    )

    index = seplan.get_benefit_cost_index(clip=False)

    assert _value_at(index, 0.2) < _value_at(index, 1.8)


def test_cost_layers_can_be_removed():
    from component.widget.cost_row import CostRow

    model = CostModel()
    row = SimpleNamespace(model=model)

    for layer_id in list(model.ids):
        CostRow.on_delete.__wrapped__(
            row, SimpleNamespace(attributes={"data-layer": layer_id})
        )

    assert model.ids == []


def test_cost_toolbar_says_costs_are_optional():
    from component.widget.questionaire_table import Table

    table = Table(gee_interface=None, model=CostModel(), aoi_model=None)

    texts = _texts(table.toolbar)

    assert cm.cost.table.optional_note_title in texts
    assert cm.cost.table.optional_note in texts


def test_cost_preview_without_cost_layers_says_so():
    from component.widget.preview_theme_btn import PreviewThemeBtn

    seplan = Seplan(SimpleNamespace(feature_collection=AOI), None, None, NO_COSTS)
    shown = []
    btn = SimpleNamespace(
        type_="cost",
        seplan=seplan,
        map_=SimpleNamespace(show_layer=lambda *args: shown.append(args)),
    )

    with pytest.raises(Exception, match=cm.cost.no_layer):
        PreviewThemeBtn.load_layer.__wrapped__(btn)

    assert shown == []


def test_dashboard_without_costs_has_no_cost_chart():
    from component.tile.dashboard_tile import ThemeDashboard

    no_layers = SimpleNamespace(ids=[])
    recipe = SimpleNamespace(
        seplan=SimpleNamespace(
            benefit_model=no_layers, constraint_model=no_layers, cost_model=no_layers
        )
    )
    dashboard = ThemeDashboard()

    _, _, cost_charts = dashboard.get_summary_charts([recipe], [{"recipe": {}}])

    assert cost_charts == {"cost_layers": [], "no_cost_recipes": ["recipe"]}


def test_dashboard_cost_panel_without_costs_says_so():
    from component.tile.dashboard_tile import ThemeDashboard

    panel = ThemeDashboard().get_cost_panels(
        {"cost_layers": [], "no_cost_recipes": ["recipe"]}
    )

    assert cm.cost.no_layer in _texts(panel)


def test_dashboard_cost_panel_names_scenarios_without_costs():
    import ipyvuetify as v

    from component.tile.dashboard_tile import ThemeDashboard

    layer_data = [{"name": "Cost", "desc": "", "unit": "$"}]
    cost_charts = {
        "cost_layers": [("with costs", layer_data, v.Html(tag="div"))],
        "no_cost_recipes": ["without costs"],
    }

    panel = ThemeDashboard().get_cost_panels(cost_charts)

    assert cm.cost.no_layer_in.format("without costs") in _texts(panel)
