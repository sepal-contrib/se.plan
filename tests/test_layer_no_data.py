"""The dashboard reports, per layer, the share of the area without data."""

import ee

from component.scripts.statistics import get_layers_no_data
from component.widget.suitability_table import get_no_data_lines

AOI = ee.FeatureCollection(ee.Geometry.Rectangle([0, 0, 2, 2]))


def test_layers_no_data_counts_area_outside_a_layer():
    west_only = ee.Image.constant(1).clip(ee.Geometry.Rectangle([0, 0, 1, 2]))
    full = ee.Image.constant(1)
    layers = [(west_only, "west", "West layer"), (full, "full", "Full layer")]

    result = get_layers_no_data(layers, AOI, sites=None).getInfo()

    assert abs(result["west"]["percent"] - 50) < 2
    assert result["west"]["name"] == "West layer"
    assert result["full"]["percent"] == 0


def test_layers_no_data_only_counts_restoration_sites():
    west_only = ee.Image.constant(1).clip(ee.Geometry.Rectangle([0, 0, 1, 2]))
    east_sites = ee.Image.pixelLonLat().select("longitude").gt(1).selfMask()

    result = get_layers_no_data([(west_only, "west", "W")], AOI, east_sites).getInfo()

    assert result["west"]["percent"] > 98


def _stats(no_data):
    area = {"suitability": {"values": [], "total": 1}, "no_data": no_data}
    return [{"recipe": {"Main area": area}}]


def test_no_data_lines_list_layers_with_missing_data():
    no_data = {
        "opportunity_cost": {"name": "Opportunity cost", "percent": 5.4},
        "slope": {"name": "Slope", "percent": 0.0},
    }

    lines = get_no_data_lines(_stats(no_data))

    assert lines == ["Main area: Opportunity cost 5.4%"]


def test_no_data_lines_empty_when_all_layers_have_data():
    assert get_no_data_lines(_stats({})) == []
    assert get_no_data_lines([{"recipe": {"Main area": {"suitability": {}}}}]) == []


def test_no_data_layers_cover_benefits_costs_and_skip_mandatory_constraint():
    from component.model import BenefitModel, ConstraintModel, CostModel
    from component.scripts.seplan import Seplan

    benefits, costs = BenefitModel(), CostModel()
    seplan = Seplan(None, benefits, ConstraintModel(), costs)

    layers = seplan.get_no_data_layers()
    ids = [layer_id for _, layer_id, _ in layers]

    assert ids == list(benefits.ids) + list(costs.ids)
    assert layers[0][2] == benefits.names[0]
