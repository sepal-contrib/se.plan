"""The cost preview must show the same total cost the index divides by."""

from types import SimpleNamespace

import ee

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
