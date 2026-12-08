"""Each benefit row tags its group, so users see which indicators are computed together."""

import pandas as pd

from component import parameter as cp
from component.message import cm
from component.model import BenefitModel
from component.widget.benefit_row import BenefitRow


def _row(model: BenefitModel, layer_id: str) -> BenefitRow:
    return BenefitRow(model, layer_id, None, None, None, None)


def _tag(row: BenefitRow):
    """The chip in the row's benefit cell and the tooltip around it."""
    tooltip = row.children[1].children[0]
    return tooltip.v_slots[0]["children"], tooltip


def test_indicators_of_one_benefit_share_a_tag():
    model = BenefitModel()

    woodfuel, _ = _tag(_row(model, "woodfuel_harvest"))
    jobs, _ = _tag(_row(model, "forest_job"))
    carbon, _ = _tag(_row(model, "ground_carbon"))

    assert woodfuel.children == [cm.subtheme["local"]]
    assert woodfuel.color == jobs.color
    assert woodfuel.color != carbon.color


def test_tag_tooltip_says_the_group_is_computed_together():
    _, tooltip = _tag(_row(BenefitModel(), "ground_carbon"))

    assert tooltip.children == [cm.benefit.table.group_tooltip]


def test_every_benefit_theme_has_its_own_colour():
    layers = pd.read_csv(cp.layer_list)
    themes = set(layers[layers.theme == "benefit"].subtheme) | {"custom"}
    colours = [cp.benefit_theme_colors[theme] for theme in themes]

    assert len(set(colours)) == len(themes)
