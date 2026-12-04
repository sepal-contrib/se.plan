"""The dashboard separates land without data from land removed by constraints."""

import ee

from component.parameter.gui_params import SUITABILITY_LEVELS
from component.scripts.statistics import get_image_stats

AOI = ee.FeatureCollection(ee.Geometry.Rectangle([0, 0, 2, 2]))
LON = ee.Image.pixelLonLat().select("longitude")
LAT = ee.Image.pixelLonLat().select("latitude")


def test_unscored_kept_land_is_no_data():
    kept = LAT.lt(1).selfMask()  # constraints remove the north half
    index = ee.Image(3).updateMask(LON.lt(1)).updateMask(kept)  # east: no data

    stats = get_image_stats(index, kept, AOI).getInfo()
    areas = {g["image"]: g["sum"] for g in stats["values"]}

    assert SUITABILITY_LEVELS[7] == "No data"
    assert set(areas) == {3, 6, 7}
    assert abs(areas[7] / areas[3] - 1) < 0.05
    assert abs(areas[6] / (areas[3] + areas[7]) - 1) < 0.05
