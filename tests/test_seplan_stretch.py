"""The 1-5 stretch uses the method's 1 km grid over potential restoration sites."""

import ee

from component.scripts.aoi_geometry import _aoi_bbox
from component.scripts.seplan import _percentile, mask_image

LONGITUDE = ee.Image.pixelLonLat().select("longitude")


def _value_at(image: ee.Image, lon: float, lat: float) -> float:
    return (
        image.rename("v")
        .reduceRegion(ee.Reducer.first(), ee.Geometry.Point(lon, lat), 100)
        .getInfo()["v"]
    )


def test_percentile_small_aoi_has_enough_samples():
    # ~11 km wide: a 10 km grid holds about one cell, so the stretch collapses
    aoi = ee.FeatureCollection(ee.Geometry.Rectangle([10, 0, 10.1, 0.1]))

    stretched = _percentile(LONGITUDE, aoi)

    assert abs(_value_at(stretched, 10.05, 0.05) - 0.5) < 0.1


def test_percentile_region_mask_limits_the_stretch():
    aoi = ee.FeatureCollection(ee.Geometry.Rectangle([0, 0, 10, 1]))
    west_half = LONGITUDE.lt(5)

    stretched = _percentile(LONGITUDE, aoi, region_mask=west_half)

    assert abs(_value_at(stretched, 2.5, 0.5) - 0.5) < 0.05
    assert _value_at(stretched, 7.5, 0.5) == 1


def test_benefit_cost_stretch_spans_restoration_sites(full_recipe):
    seplan = full_recipe.seplan
    aoi = seplan.aoi_model.feature_collection
    constraints = seplan.constraint_model
    idx = constraints.ids.index("treecover_with_potential")
    sites = mask_image(
        constraints.assets[idx], constraints.data_type[idx], constraints.values[idx]
    )

    stretched = seplan.get_benefit_cost_index(clip=True).updateMask(sites)
    pct = (
        stretched.rename("v")
        .reduceRegion(
            ee.Reducer.percentile([3, 97]), _aoi_bbox(aoi), 1000, maxPixels=1e13
        )
        .getInfo()
    )

    assert abs(pct["v_p3"]) < 0.01
    assert abs(pct["v_p97"] - 1) < 0.01


def test_percentile_without_sites_uses_the_whole_aoi():
    aoi = ee.FeatureCollection(ee.Geometry.Rectangle([0, 0, 1, 1]))
    no_sites = LONGITUDE.lt(-5).selfMask()

    stretched = _percentile(LONGITUDE, aoi, region_mask=no_sites)

    assert abs(_value_at(stretched, 0.5, 0.5) - 0.5) < 0.05


def test_percentile_region_with_low_end_zero_keeps_its_own_scale():
    aoi = ee.FeatureCollection(ee.Geometry.Rectangle([0, 0, 10, 1]))
    steps = LONGITUDE.floor()  # 0..9; the west half holds 0..4, so p3 = 0

    stretched = _percentile(steps, aoi, region_mask=LONGITUDE.lt(5))

    assert abs(_value_at(stretched, 2.5, 0.5) - 0.5) < 0.05


def test_percentile_of_an_image_without_data_stays_masked():
    # e.g. benefit and cost layers with data on different sites only
    aoi = ee.FeatureCollection(ee.Geometry.Rectangle([0, 0, 1, 1]))
    empty = LONGITUDE.updateMask(0)

    stretched = _percentile(empty, aoi, region_mask=LONGITUDE.gt(0.5).selfMask())

    assert _value_at(stretched, 0.7, 0.5) is None
