"""All benefit weights at 0 must stop the computation with a clear message."""

import ee
import pytest

from component.message import cm
from component.model import BenefitModel, ConstraintModel, CostModel
from component.scripts.seplan import Seplan


class _Aoi:
    feature_collection = ee.FeatureCollection(ee.Geometry.Rectangle([0, 0, 1, 1]))


def _seplan(weights):
    benefits = BenefitModel()
    benefits.weights = weights(len(benefits.weights))
    return Seplan(_Aoi(), benefits, ConstraintModel(), CostModel())


def test_all_zero_weights_stop_the_index():
    seplan = _seplan(lambda n: [0] * n)

    with pytest.raises(ValueError, match=cm.map.error.no_weight):
        seplan.get_benefit_index()


def test_one_weight_above_zero_is_enough():
    seplan = _seplan(lambda n: [0] * (n - 1) + [1])

    assert isinstance(seplan.get_benefit_index(), ee.Image)


def test_no_benefit_stops_the_index():
    seplan = _seplan(lambda n: [])

    with pytest.raises(ValueError, match=cm.map.error.no_weight):
        seplan.get_benefit_index()
