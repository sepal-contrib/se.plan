"""A site with a total cost of 0 has the best ratio, and it does not set the scale."""

from types import SimpleNamespace

import ee

from component.scripts.seplan import Seplan

LONGITUDE = ee.Image.pixelLonLat().select("longitude")
AOI = ee.FeatureCollection(ee.Geometry.Rectangle([0, 0, 2, 1]))
NO_CONSTRAINTS = SimpleNamespace(assets=[], ids=[], names=[])
# free west of lon 0.5 (a quarter of the AOI), a cost of 1 east of it
FREE_WEST = LONGITUDE.gte(0.5)


def _value_at(image: ee.Image, lon: float):
    return (
        image.rename("v")
        .reduceRegion(ee.Reducer.first(), ee.Geometry.Point(lon, 0.5), 100)
        .getInfo()["v"]
    )


def _index(benefit: ee.Image, cost: ee.Image, sites=None) -> ee.Image:
    costs = SimpleNamespace(assets=[cost], ids=["cost"], names=["Cost"])
    seplan = Seplan(
        SimpleNamespace(feature_collection=AOI), None, NO_CONSTRAINTS, costs
    )
    seplan.get_benefit_index = lambda clip=True: benefit
    if sites is not None:
        seplan.get_restoration_sites = lambda: sites
    return seplan.get_benefit_cost_index(clip=False)


def test_free_site_gets_the_top_of_the_scale():
    index = _index(LONGITUDE.add(1), FREE_WEST)

    assert _value_at(index, 0.2) == 1


def test_free_sites_do_not_set_the_scale():
    index = _index(LONGITUDE.add(1), FREE_WEST)

    # the lowest paid ratio is the low end of the scale, not the free sites' 0
    assert _value_at(index, 0.52) < 0.05


def test_free_site_without_benefit_data_stays_no_data():
    benefit = LONGITUDE.add(1).updateMask(LONGITUDE.gt(0.3))

    index = _index(benefit, FREE_WEST)

    assert _value_at(index, 0.2) is None


def test_site_where_restoration_pays_gets_the_top_of_the_scale():
    # a negative total cost, e.g. a custom opportunity cost given as land rent
    paying_west = FREE_WEST.subtract(0.3)

    index = _index(LONGITUDE.add(1), paying_west)

    assert _value_at(index, 0.2) == 1


def test_free_sites_stay_out_of_the_scale_on_restoration_sites():
    # sites east of lon 0.25: free sites at 0.25-0.5, paid sites from 0.5
    sites = LONGITUDE.gt(0.25).selfMask()

    index = _index(LONGITUDE.add(1), FREE_WEST, sites)

    assert _value_at(index, 0.4) == 1
    assert _value_at(index, 0.52) < 0.05
