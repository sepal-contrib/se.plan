"""In the dark theme, the layer tables highlight the row under the mouse subtly."""

from component.model import BenefitModel, CostModel
from component.widget.questionaire_table import Table


def _styles(table: Table):
    return [
        text
        for child in table.children
        if getattr(child, "tag", None) == "style"
        for text in child.children
    ]


def test_layer_tables_dim_the_dark_row_highlight():
    # the constraint table is the same Table, but its rows need an AOI to build
    for model in (BenefitModel(), CostModel()):
        table = Table(gee_interface=None, model=model, aoi_model=None)

        assert "seplan-layer-table" in table.table.class_
        css = " ".join(_styles(table))
        # one class more than Vuetify's own rule, so it wins without !important
        assert ".theme--dark.v-data-table.seplan-layer-table tbody tr:hover" in css
        assert "rgba(255, 255, 255, 0.08)" in css
