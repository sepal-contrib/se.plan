"""Benefit quintile classes: 0 is the lowest benefit, only no-data stays empty."""

import ee

from component.scripts.seplan import quintiles

AOI = ee.FeatureCollection(ee.Geometry.Rectangle([0, 0, 10, 1]))
# values 0..9, one per degree of longitude
STEPS = ee.Image.pixelLonLat().select("longitude").floor()


def _value_at(image: ee.Image, lon: float, lat: float = 0.5):
    return (
        image.rename("v")
        .reduceRegion(ee.Reducer.first(), ee.Geometry.Point(lon, lat), 100)
        .getInfo()["v"]
    )


def test_zero_benefit_gets_lowest_class():
    classes = quintiles(STEPS, AOI)

    assert _value_at(classes, 0.5) == 1


def test_no_data_benefit_stays_empty():
    classes = quintiles(STEPS.updateMask(STEPS.lt(9)), AOI)

    assert _value_at(classes, 9.5) is None
    assert _value_at(classes, 8.5) == 5


def test_partly_masked_benefit_cell_is_fully_scored():
    # edge cells of a resampled layer have a mask between 0 and 1
    classes = quintiles(STEPS.updateMask(0.5), AOI)

    assert _value_at(classes.mask(), 4.5) == 1


def test_exported_benefit_scores_zero_like_the_index():
    from types import SimpleNamespace

    from component.model import BenefitModel
    from component.widget.export_dialog import ExportMapDialog

    benefits = BenefitModel()
    benefits.assets = [STEPS] + list(benefits.assets[1:])
    seplan = SimpleNamespace(
        benefit_model=benefits,
        constraint_model=None,
        cost_model=None,
        aoi_model=SimpleNamespace(feature_collection=AOI),
    )
    dialog = SimpleNamespace(recipe=SimpleNamespace(seplan=seplan))

    exported = ExportMapDialog.get_ee_image(dialog, "benefit", benefits.ids[0])

    assert _value_at(exported, 0.5) == 1


def test_benefit_preview_shows_zero_values():
    from types import SimpleNamespace

    from component.widget.benefit_row import BenefitRow

    shown = {}
    row = SimpleNamespace(
        asset=STEPS,
        name="steps",
        aoi_model=SimpleNamespace(feature_collection=AOI),
        preview_map=SimpleNamespace(
            show_layer=lambda image, *_: shown.update(image=image)
        ),
    )

    BenefitRow.on_show_map.__wrapped__(row)

    assert _value_at(shown["image"], 0.5) == 0


def test_benefit_without_data_in_the_aoi_stays_empty():
    # e.g. a default layer outside the LMIC countries: its percentiles are null
    elsewhere = STEPS.clip(ee.Geometry.Rectangle([50, 50, 51, 51]))

    classes = quintiles(elsewhere, AOI)

    assert _value_at(classes, 0.5) is None
