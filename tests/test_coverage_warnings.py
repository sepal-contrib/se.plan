"""The dashboard, the CSV export and the scenario comparison show the coverage warning."""

from types import SimpleNamespace

import ee

from component.scripts import statistics
from component.tile.dashboard_components import (
    DashboardComputeComponent,
    DownloadComponent,
)
from component.widget import scenarios_dialog
from component.widget.alert_state import Alert
from component.widget.scenarios_dialog import CompareScenariosDialog

AOI = ee.FeatureCollection(ee.Geometry.Rectangle([0, 0, 1, 1]))


def _texts(widget):
    if isinstance(widget, str):
        return [widget]
    return [t for child in getattr(widget, "children", []) for t in _texts(child)]


def _recipe(name: str):
    return SimpleNamespace(
        recipe_session_path=f"/recipes/{name}.json",
        get_recipe_name=lambda: name,
        seplan=SimpleNamespace(
            get_constraint_index=lambda: None, get_suitability_map=lambda: None
        ),
        seplan_aoi=SimpleNamespace(feature_collection=AOI),
    )


async def test_summary_statistics_pass_the_warning_on(monkeypatch):
    async def check(gee_interface, seplan):
        return "Few sites have carbon data."

    async def stats(gee_interface, recipe):
        return {"stats": 1}

    monkeypatch.setattr(statistics, "check_coverage_async", check)
    monkeypatch.setattr(statistics, "_get_summary_statistics_sequential", stats)
    warnings = []

    result = await statistics.get_summary_statistics_async(
        None, _recipe("a"), on_warning=warnings.append
    )

    assert result == {"stats": 1}
    assert warnings == ["Few sites have carbon data."]


def test_dashboard_shows_the_warning():
    alert = Alert()
    component = DashboardComputeComponent(None, _recipe("a"), alert, None)

    component.btn_dashboard._start_kwargs["on_warning"]("Few sites have data.")

    assert "Few sites have data." in _texts(alert)
    assert alert.type == "warning"


def test_csv_export_keeps_the_warning_after_saving():
    alert = Alert()
    component = DownloadComponent(None, _recipe("a"), alert)

    component.btn_download._start_kwargs["on_warning"]("Few sites have data.")
    component._on_saved("/results/a.csv")

    texts = " ".join(_texts(alert))
    assert "Few sites have data." in texts and "/results/a.csv" in texts


async def test_compared_statistics_name_each_warning(monkeypatch):
    async def stats(gee_interface, recipe, on_warning=None):
        on_warning(f"Gaps in {recipe.get_recipe_name()}.")
        return {}

    monkeypatch.setattr(scenarios_dialog, "get_summary_statistics_async", stats)
    dialog = SimpleNamespace(gee_interface=None, alert=Alert())

    await CompareScenariosDialog.get_all_summary_statistics(
        dialog, [_recipe("north"), _recipe("south")]
    )

    texts = _texts(dialog.alert)
    assert "north: Gaps in north." in texts
    assert "south: Gaps in south." in texts


async def test_compared_maps_name_each_warning(monkeypatch):
    async def check(gee_interface, seplan):
        return "Few sites have data." if seplan is south.seplan else None

    async def resolved(*_):
        return None

    monkeypatch.setattr(scenarios_dialog, "check_coverage_async", check)
    gee = SimpleNamespace(get_map_id_async=resolved, get_info_async=resolved)
    dialog = SimpleNamespace(gee_interface=gee, alert=Alert())
    north, south = _recipe("north"), _recipe("south")

    await CompareScenariosDialog.get_maps(dialog, [north, south])

    assert _texts(dialog.alert) == ["south: Few sites have data."]
