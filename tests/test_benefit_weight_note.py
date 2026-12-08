"""The toolbars carry one footnote line: benefit groups, and optional costs."""

from component import parameter as cp
from component.message import cm
from component.model import BenefitModel, CostModel
from component.widget.questionaire_table import Table


def _texts(widget):
    """All the text in an ipyvuetify widget tree."""
    if isinstance(widget, str):
        return [widget]
    return [t for child in getattr(widget, "children", []) for t in _texts(child)]


def test_benefit_toolbar_shows_the_group_footnote():
    table = Table(gee_interface=None, model=BenefitModel(), aoi_model=None)

    assert f"* {cm.benefit.table.group_note}" in _texts(table.toolbar)


def test_benefit_header_points_to_the_footnote():
    assert cp.table_headers["benefit"]["theme"].endswith("*")


def test_cost_toolbar_shows_the_optional_footnote():
    table = Table(gee_interface=None, model=CostModel(), aoi_model=None)

    texts = _texts(table.toolbar)

    assert f"* {cm.cost.table.optional_note}" in texts
    assert f"* {cm.benefit.table.group_note}" not in texts
