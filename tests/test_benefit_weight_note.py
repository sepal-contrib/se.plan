"""The benefit toolbar must tell users that weights apply per benefit."""

from component.message import cm
from component.model import BenefitModel, CostModel
from component.widget.questionaire_table import Table


def _texts(widget):
    """All the text in an ipyvuetify widget tree."""
    if isinstance(widget, str):
        return [widget]
    return [t for child in getattr(widget, "children", []) for t in _texts(child)]


def test_benefit_toolbar_shows_weight_note():
    table = Table(gee_interface=None, model=BenefitModel(), aoi_model=None)

    texts = _texts(table.toolbar)

    assert cm.benefit.table.weight_note_title in texts
    assert cm.benefit.table.weight_note in texts


def test_cost_toolbar_has_no_weight_note():
    table = Table(gee_interface=None, model=CostModel(), aoi_model=None)

    assert cm.benefit.table.weight_note not in _texts(table)
