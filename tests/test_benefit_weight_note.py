"""The benefit table must tell users that weights apply per benefit."""

from component.message import cm
from component.model import BenefitModel, CostModel
from component.widget.questionaire_table import Table


def _has_weight_note(table: Table) -> bool:
    return any(
        getattr(child, "children", None) == [cm.benefit.table.weight_note]
        for child in table.children
    )


def test_benefit_table_shows_weight_note():
    table = Table(gee_interface=None, model=BenefitModel(), aoi_model=None)
    assert _has_weight_note(table)


def test_cost_table_has_no_weight_note():
    table = Table(gee_interface=None, model=CostModel(), aoi_model=None)
    assert not _has_weight_note(table)
