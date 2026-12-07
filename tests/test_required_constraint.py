"""The tree-cover constraint row says it is required and cannot be deleted."""

from pathlib import Path
from types import SimpleNamespace

from component.message import cm
from component.model import ConstraintModel
from component.widget.constraint_row import ConstraintRow

GEE = SimpleNamespace(create_task=lambda **_: SimpleNamespace(cancel=lambda: None))
TEMPLATE = Path(ConstraintRow.template_file).read_text()


def _row(model: ConstraintModel, layer_id: str, aoi_model) -> ConstraintRow:
    return ConstraintRow(
        model=model,
        layer_id=layer_id,
        dialog=None,
        aoi_model=aoi_model,
        alert=None,
        preview_map=None,
        gee_interface=GEE,
    )


def test_tree_cover_row_is_required(empty_recipe):
    model = ConstraintModel()
    model.add("t", "Protected areas", "protected_areas", "asset", "", "", "binary")

    tree_cover = _row(model, "treecover_with_potential", empty_recipe.seplan_aoi)
    protected = _row(model, "protected_areas", empty_recipe.seplan_aoi)

    assert tree_cover.required is True
    assert protected.required is False
    assert tree_cover.required_label == cm.constraint.table.required
    assert tree_cover.required_tooltip == cm.constraint.table.required_tooltip


def test_row_template_shows_chip_and_disables_delete():
    assert "{{ required_label }}" in TEMPLATE
    assert "{{ required_tooltip }}" in TEMPLATE
    assert ':disabled="required"' in TEMPLATE
