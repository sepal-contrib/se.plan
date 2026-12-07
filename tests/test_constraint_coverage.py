"""A constraint layer smaller than the AOI must not remove the land it does not cover."""

import ee

from component.scripts.seplan import mask_image, reduce_constraints

# a binary constraint that covers only lon 0..1; the user removes value 1
PARTIAL_LAYER = ee.Image.constant(0).clip(ee.Geometry.Rectangle([0, 0, 1, 1]))


def _kept_at(lon: float, lat: float = 0.5):
    kept = reduce_constraints([[mask_image(PARTIAL_LAYER, "binary", [1]), "x"]])
    return (
        kept.rename("v")
        .reduceRegion(ee.Reducer.first(), ee.Geometry.Point(lon, lat), 100)
        .getInfo()["v"]
    )


def test_constraint_applies_inside_its_layer():
    assert _kept_at(0.5) == 1


def test_constraint_reads_no_data_as_zero_outside_its_layer():
    assert _kept_at(1.5) == 1
