"""The cost preview must show the same total cost the index divides by."""

from types import SimpleNamespace

import ee

from component import parameter as cp
from component.scripts.seplan import Seplan
from component.widget.preview_theme_btn import PreviewThemeBtn

LONGITUDE = ee.Image.pixelLonLat().select("longitude")
AOI = ee.FeatureCollection(ee.Geometry.Rectangle([0, 0, 2, 1]))


def _value_at(image: ee.Image, lon: float):
    return (
        image.rename("v")
        .reduceRegion(ee.Reducer.first(), ee.Geometry.Point(lon, 0.5), 100)
        .getInfo()["v"]
    )


def test_cost_preview_shows_where_a_cost_layer_has_no_data():
    costs = SimpleNamespace(
        assets=[ee.Image(10).updateMask(LONGITUDE.gte(1)), ee.Image(5)],
        ids=["a", "b"],
    )
    seplan = Seplan(SimpleNamespace(feature_collection=AOI), None, None, costs)
    shown = {}
    btn = SimpleNamespace(
        type_="cost",
        seplan=seplan,
        map_=SimpleNamespace(show_layer=lambda layer, *_: shown.update(layer=layer)),
    )

    PreviewThemeBtn.load_layer.__wrapped__(btn)

    assert _value_at(shown["layer"], 0.5) is None
    assert _value_at(shown["layer"], 1.5) == 15


def _texts(widget):
    """All the text in an ipyvuetify widget tree."""
    if isinstance(widget, str):
        return [widget]
    return [t for child in getattr(widget, "children", []) for t in _texts(child)]


def _styles(widget):
    """All the inline styles in an ipyvuetify widget tree."""
    if isinstance(widget, str):
        return []
    own = [widget.style_] if getattr(widget, "style_", None) else []
    return own + [
        s for child in getattr(widget, "children", []) for s in _styles(child)
    ]


def test_legend_shows_extra_entries():
    from component.widget.legend import Legend

    legend = Legend()
    legend.update_legend(
        "gradient", "legend", [0, 1], ["#000", "#fff"], items=[("No data", "#9e9e9e")]
    )

    assert "No data" in _texts(legend.widget)
    assert any("#9e9e9e" in style for style in _styles(legend.widget))


def test_no_data_layer_marks_gaps_inside_the_aoi():
    from component.widget.preview_map_dialog import no_data_layer

    layer = ee.Image(5).updateMask(LONGITUDE.gte(1))
    gaps = no_data_layer(layer, AOI)

    assert _value_at(gaps, 0.5) == 1
    assert _value_at(gaps, 1.5) is None
    assert _value_at(gaps, 2.5) is None  # outside the AOI


async def test_preview_draws_no_data_for_benefit_and_cost_only():
    from component.widget.preview_map_dialog import PreviewMapDialog

    async def get_map_id_async(image, vis=None):
        return vis

    async def get_info_async(_):
        return [[0, 0], [1, 0], [1, 1]]

    dialog = SimpleNamespace(
        gee_interface=SimpleNamespace(
            get_map_id_async=get_map_id_async, get_info_async=get_info_async
        )
    )
    layer = ee.Image(5)

    *_, cost_gaps = await PreviewMapDialog.get_maps(
        dialog, AOI, layer, None, {}, "cost"
    )
    *_, constraint_gaps = await PreviewMapDialog.get_maps(
        dialog, AOI, layer, None, {}, "constraint"
    )

    assert cost_gaps["palette"] == [cp.SUITABILITY_COLORS[7]]
    assert constraint_gaps is None


def test_cost_layer_preview_shows_zero_values():
    from component.widget.cost_row import CostRow

    shown = {}
    row = SimpleNamespace(
        asset=ee.Image(0),
        name="free land",
        aoi_model=SimpleNamespace(feature_collection=AOI),
        preview_map=SimpleNamespace(
            show_layer=lambda image, *_: shown.update(image=image)
        ),
    )

    CostRow.on_show_map.__wrapped__(row)

    assert _value_at(shown["image"], 0.5) == 0


async def test_preview_range_of_a_layer_without_data_falls_back_to_0_1():
    from component.widget.preview_map_dialog import PreviewMapDialog

    async def get_info_async(_):
        return {"b1_max": None, "b1_min": None}

    dialog = SimpleNamespace(
        gee_interface=SimpleNamespace(get_info_async=get_info_async)
    )

    assert await PreviewMapDialog.get_min_max(dialog, ee.Image(1), AOI) == (0, 1)
