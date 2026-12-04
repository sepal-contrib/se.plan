"""Layer charts must ignore area keys that are not layer themes."""

from component.scripts.plots import parse_layer_data


def test_parse_layer_data_ignores_no_data_key():
    summary = {
        "Main": {
            "benefit": [{"ground_carbon": {"values": {"mean": 2.0}, "total": [2]}}],
            "cost": [],
            "constraint": [],
            "suitability": {"values": [], "total": 1},
            "no_data": {
                "opportunity_cost": {"name": "Opportunity cost", "percent": 5.4}
            },
            "color": "#000",
        }
    }

    names, values, colors, *_ = parse_layer_data(summary, "ground_carbon")

    assert (names, values, colors) == (["Main"], [2.0], ["#000"])


def test_theme_dashboard_renders_with_no_data(empty_recipe):
    from component.tile.dashboard_tile import ThemeDashboard

    seplan = empty_recipe.seplan

    def layers(model, key):
        return [{i: {"values": {key: 1.0}, "total": [1]}} for i in model.ids]

    area = {
        "benefit": layers(seplan.benefit_model, "mean"),
        "cost": layers(seplan.cost_model, "sum"),
        "constraint": layers(seplan.constraint_model, "percent"),
        "suitability": {"values": [{"image": 7, "sum": 1.0}], "total": 1.0},
        "no_data": {"opportunity_cost": {"name": "Opportunity cost", "percent": 5.4}},
        "color": "#000",
    }

    dashboard = ThemeDashboard().set_summary([empty_recipe], [{"r": {"Main": area}}])

    assert dashboard.content.children
