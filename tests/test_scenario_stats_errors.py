"""Scenario statistics must raise a recipe's error, not pass it on as a result."""

from types import SimpleNamespace

import pytest

from component.message import cm
from component.widget import scenarios_dialog
from component.widget.alert_state import Alert
from component.widget.scenarios_dialog import CompareScenariosDialog


async def test_scenario_statistics_raise_the_recipe_error(monkeypatch):
    async def fake_stats(_, recipe, on_warning=None):
        if recipe == "no weights":
            raise ValueError(cm.map.error.no_weight)
        return {"ok": {}}

    monkeypatch.setattr(scenarios_dialog, "get_summary_statistics_async", fake_stats)
    dialog = SimpleNamespace(gee_interface=None, alert=Alert())

    with pytest.raises(ValueError, match=cm.map.error.no_weight):
        await CompareScenariosDialog.get_all_summary_statistics(
            dialog, ["fine", "no weights"]
        )
