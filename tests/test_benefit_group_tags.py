"""Each benefit row tags its group, so users see which indicators are computed together."""

import ipyvuetify as v
import pandas as pd

from component import parameter as cp
from component.message import cm
from component.model import BenefitModel, CostModel
from component.widget.benefit_row import BenefitRow
from component.widget.cost_row import CostRow


def _row(model: BenefitModel, layer_id: str) -> BenefitRow:
    return BenefitRow(model, layer_id, None, None, None, None)


def _tag(row: BenefitRow) -> v.Chip:
    """The tag in the row's benefit cell."""
    return row.children[1].children[0]


def _contrast_with_white(hex_colour: str) -> float:
    channels = [int(hex_colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [
        c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels
    ]
    luminance = 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]
    return 1.05 / (luminance + 0.05)


def test_indicators_of_one_benefit_share_a_tag():
    model = BenefitModel()

    woodfuel = _tag(_row(model, "woodfuel_harvest"))
    jobs = _tag(_row(model, "forest_job"))
    carbon = _tag(_row(model, "ground_carbon"))

    assert woodfuel.children == [cm.subtheme["local"]]
    assert woodfuel.color == jobs.color
    assert woodfuel.color != carbon.color


def test_tag_is_a_plain_chip_without_tooltip():
    assert isinstance(_tag(_row(BenefitModel(), "ground_carbon")), v.Chip)


def test_every_benefit_theme_has_its_own_readable_colour():
    layers = pd.read_csv(cp.layer_list)
    themes = set(layers[layers.theme == "benefit"].subtheme) | {"custom"}
    colours = [cp.benefit_theme_colors[theme] for theme in themes]

    assert len(set(colours)) == len(themes)
    # white tag text stays readable (WCAG AA for small text)
    assert all(_contrast_with_white(colour) >= 4.5 for colour in colours)


def test_action_buttons_are_evenly_spaced():
    benefit = _row(BenefitModel(), "ground_carbon")
    cost = CostRow(CostModel(), "opportunity_cost", None, None, None, None)

    for row in (benefit, cost):
        first, second, last = row.children[0].children
        assert "mr-2" in first.class_ and "mr-2" in second.class_
        assert "mr-2" not in (last.class_ or "")
