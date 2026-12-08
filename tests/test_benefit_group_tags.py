"""Each benefit row tags its group, so users see which indicators are computed together."""

import math

import ipyvuetify as v
import pandas as pd

from component import parameter as cp
from component.message import cm
from component.model import BenefitModel, CostModel
from component.widget.benefit_row import BenefitRow
from component.widget.cost_row import CostRow
from component.widget.questionaire_table import Table

THEMES = ("light", "dark")


def _row(model: BenefitModel, layer_id: str) -> BenefitRow:
    return BenefitRow(model, layer_id, None, None, None, None)


def _tag(row: BenefitRow) -> v.Chip:
    """The tag in the row's benefit cell."""
    return row.children[1].children[0]


def _linear(hex_colour: str):
    channels = [int(hex_colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    return [
        c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels
    ]


def _contrast(a: str, b: str) -> float:
    def luminance(colour):
        r, g, b_ = _linear(colour)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b_

    high, low = sorted([luminance(a), luminance(b)], reverse=True)
    return (high + 0.05) / (low + 0.05)


def _lab_distance(a: str, b: str) -> float:
    """CIE76 colour difference: under about 10, two fills look alike."""

    def lab(colour):
        r, g, b_ = _linear(colour)
        x = (0.4124 * r + 0.3576 * g + 0.1805 * b_) / 0.95047
        y = 0.2126 * r + 0.7152 * g + 0.0722 * b_
        z = (0.0193 * r + 0.1192 * g + 0.9505 * b_) / 1.08883

        def f(t):
            return t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116

        return 116 * f(y) - 16, 500 * (f(x) - f(y)), 200 * (f(y) - f(z))

    return math.dist(lab(a), lab(b))


def _benefit_themes():
    layers = pd.read_csv(cp.layer_list)
    return sorted(set(layers[layers.theme == "benefit"].subtheme) | {"custom"})


def test_indicators_of_one_benefit_share_a_tag():
    model = BenefitModel()

    woodfuel = _tag(_row(model, "woodfuel_harvest"))
    jobs = _tag(_row(model, "forest_job"))
    carbon = _tag(_row(model, "ground_carbon"))

    assert woodfuel.children == [cm.subtheme["local"]]
    assert woodfuel.class_ == jobs.class_
    assert woodfuel.class_ != carbon.class_


def test_tag_is_a_plain_chip_without_tooltip():
    assert isinstance(_tag(_row(BenefitModel(), "ground_carbon")), v.Chip)


def test_tags_are_readable_and_distinct_in_both_themes():
    themes = _benefit_themes()

    for ui_theme in THEMES:
        colours = {t: cp.benefit_tag_colors[t][ui_theme] for t in themes}
        assert all(_contrast(bg, text) >= 4.5 for bg, text in colours.values())
        fills = [bg for bg, _ in colours.values()]
        assert all(
            _lab_distance(a, b) >= 10
            for i, a in enumerate(fills)
            for b in fills[i + 1 :]
        )


def test_light_tags_are_lighter_than_dark_tags():
    def lightness(colour):
        r, g, b_ = _linear(colour)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b_

    for theme in _benefit_themes():
        light, dark = (cp.benefit_tag_colors[theme][t][0] for t in THEMES)
        assert lightness(light) > lightness(dark)


def test_benefit_table_styles_the_tags_per_theme():
    table = Table(gee_interface=None, model=BenefitModel(), aoi_model=None)
    css = " ".join(
        text
        for child in table.children
        if getattr(child, "tag", None) == "style"
        for text in child.children
    )

    for theme in _benefit_themes():
        for ui_theme in THEMES:
            background, text = cp.benefit_tag_colors[theme][ui_theme]
            rule = f".v-chip.seplan-tag.theme--{ui_theme}.seplan-tag--{theme}"
            assert rule in css
            assert background in css and text in css


def test_action_buttons_are_evenly_spaced():
    benefit = _row(BenefitModel(), "ground_carbon")
    cost = CostRow(CostModel(), "opportunity_cost", None, None, None, None)

    for row in (benefit, cost):
        first, second, last = row.children[0].children
        assert "mr-2" in first.class_ and "mr-2" in second.class_
        assert "mr-2" not in (last.class_ or "")
