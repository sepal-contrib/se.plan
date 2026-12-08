import logging
from typing import List, Tuple

import ipyvuetify as v
from sepal_ui import sepalwidgets as sw

from component.message import cm
from component.model.recipe import Recipe
from component.parameter.vis_params import PLOT_COLORS
from component.scripts.plots import (
    get_bars_chart,
    get_suitability_charts,
    parse_layer_data,
)
from component.scripts.seplan import Seplan
from component.types import (
    BenefitChartsData,
    ConstraintChartsData,
    CostChartData,
    RecipeStatsDict,
)
from component.widget.dashboard_layer_panels import LayerFull, LayerPercentage
from component.widget.suitability_table import get_no_data_note, get_summary_table

logger = logging.getLogger("SEPLAN")


class ThemeDashboard(sw.Card):
    seplan: Seplan
    "Seplan object used to retrieve the layer description and units"

    def __init__(self, theme_toggle=None):
        super().__init__()
        self.theme_toggle = theme_toggle
        self.title = sw.CardTitle(children=[cm.dashboard.theme.title])
        self.content = sw.CardText()
        self.alert = sw.Alert().add_msg(cm.dashboard.theme.disclaimer, "warning")

        self.children = [self.title, self.alert, self.content]

    def get_summary_charts(
        self, recipes: Tuple[Recipe], summary_stats: Tuple[RecipeStatsDict]
    ) -> Tuple[BenefitChartsData, ConstraintChartsData, CostChartData]:
        """Get the summary charts for the benefit, cost and constraint themes.

        ** Recipes are required here because we need to extract the metadata from the seplan models.
        """
        assert len(recipes) == len(
            summary_stats
        ), "The number of recipes and summary_stats should be the same"

        # We cannot put all the charts from the different scenarios in the same list because they
        # might have different layers

        # Set the default structure, based on the type
        benefit_charts: BenefitChartsData = {}  # type: ignore
        constraint_charts: ConstraintChartsData = {}  # type: ignore
        cost_charts: CostChartData = {"cost_layers": [], "no_cost_recipes": []}  # type: ignore

        for recipe, scenario_stats in zip(recipes, summary_stats):

            recipe_name, scenario_stats = list(scenario_stats.items())[0]

            for layer_id in recipe.seplan.benefit_model.ids:

                benefit_charts.setdefault(layer_id, [])

                aoi_names, values, colors, min_, max_ = parse_layer_data(
                    scenario_stats, layer_id
                )

                layer_data = recipe.seplan.benefit_model.get_layer_data(layer_id)

                w_chart = get_bars_chart(
                    categories=aoi_names,
                    values=[values],
                    custom_item_color=True,
                    custom_item_colors=[colors],
                    series_names=[layer_data.get("name")],
                    show_legend=False,
                    bars_width=50,
                    min_value=min_,
                    max_value=max_,
                    theme_toggle=self.theme_toggle,
                )

                # Get all the layers for the benefit theme
                benefit_charts[layer_id].append((recipe_name, layer_data, w_chart))

            # Get all the layers for the constraint theme
            for layer_id in recipe.seplan.constraint_model.ids:
                constraint_charts.setdefault(layer_id, [])

                layer_data = recipe.seplan.constraint_model.get_layer_data(layer_id)
                aoi_names, values, colors, *_ = parse_layer_data(
                    scenario_stats, layer_id
                )

                constraint_charts[layer_id].append(
                    (recipe_name, layer_data, values, colors)
                )

            if not recipe.seplan.cost_model.ids:
                cost_charts["no_cost_recipes"].append(recipe_name)
                continue

            # Each of the series has to be one of the costs in the cost model
            layers_data, aoi_names, values, colors, series_names = [], [], [], [], []
            for layer_id in recipe.seplan.cost_model.ids:

                layer_data = recipe.seplan.cost_model.get_layer_data(layer_id)

                layers_data.append(layer_data)
                aoi_name, value, *_ = parse_layer_data(scenario_stats, layer_id)
                aoi_names.append(aoi_name)
                values.append(value)
                series_names.append(layer_data["name"])
                # TODO: make the theme a traits
                colors.append(
                    PLOT_COLORS.get(layer_data["id"], {"dark": None}).get("dark")
                )

            w_chart = get_bars_chart(
                categories=aoi_names[0],
                values=values,
                series_names=series_names,
                series_colors=colors,
                bars_width=80,
                theme_toggle=self.theme_toggle,
            )
            cost_charts["cost_layers"].append((recipe_name, layers_data, w_chart))

        return benefit_charts, constraint_charts, cost_charts

    def get_benefit_panels(self, benefit_charts: BenefitChartsData):
        """Get the benefit panels for the dashboard."""
        ben = v.Html(tag="h2", children=[cm.theme.benefit.capitalize()])
        ben_txt = sw.Markdown("  \n".join(cm.dashboard.theme.benefit.description))
        ben_header = v.ExpansionPanelHeader(children=[ben])

        benefit_panels = []
        for layer_id, charts_data in benefit_charts.items():
            layer_data = charts_data[0][1]
            # Get all charts for that layer
            layer_charts = [chart for _, _, chart in charts_data]
            recipe_names = [recipe_name for recipe_name, _, _ in charts_data]
            layer_panel = LayerFull(layer_data, layer_charts, recipe_names)
            benefit_panels.append(layer_panel)

        ben_content = v.ExpansionPanelContent(children=[ben_txt, *benefit_panels])
        ben_panel = v.ExpansionPanel(children=[ben_header, ben_content])

        return ben_panel

    def get_cost_panels(self, cost_charts: CostChartData):
        """Get the cost panels for the dashboard."""
        cost = v.Html(tag="h2", children=[cm.theme.cost.capitalize()])
        cost_header = v.ExpansionPanelHeader(children=[cost])

        if not cost_charts["cost_layers"]:
            no_layer = v.Html(tag="p", children=[cm.cost.no_layer])
            cost_content = v.ExpansionPanelContent(children=[no_layer])
            return v.ExpansionPanel(children=[cost_header, cost_content])

        layer_data = cost_charts["cost_layers"][0][1]
        recipe_names = [recipe_name for recipe_name, _, _ in cost_charts["cost_layers"]]
        cost_txt = sw.Markdown("  \n".join(cm.dashboard.theme.cost.description))

        cost_panels = [
            LayerFull(
                layer_data,
                [chart for _, _, chart in cost_charts["cost_layers"]],
                recipe_names,
            )
        ]

        no_cost = cost_charts.get("no_cost_recipes")
        if no_cost:
            no_cost_note = cm.cost.no_layer_in.format(", ".join(no_cost))
            cost_panels.append(v.Html(tag="p", class_="mt-3", children=[no_cost_note]))

        cost_content = v.ExpansionPanelContent(children=[cost_txt, *cost_panels])
        cost_panel = v.ExpansionPanel(children=[cost_header, cost_content])

        return cost_panel

    def get_constraint_panels(self, constraint_charts: ConstraintChartsData):
        """Get the constraint panels for the dashboard."""
        const = v.Html(tag="h2", children=[cm.theme.constraint.capitalize()])
        const_txt = sw.Markdown("  \n".join(cm.dashboard.theme.constraint.description))
        const_header = v.ExpansionPanelHeader(children=[const])

        constraint_charts_data = []
        for layer_id, constraint_charts in constraint_charts.items():
            layer_data = constraint_charts[0][1]
            values, colors = zip(
                *[(values, colors) for _, _, values, colors in constraint_charts]
            )

            constraint_charts_data.append(LayerPercentage(layer_data, values, colors))

        const_content = v.ExpansionPanelContent(
            children=[const_txt, *constraint_charts_data]
        )
        const_panel = v.ExpansionPanel(children=[const_header, const_content])

        return const_panel

    def set_summary(
        self, recipes: Tuple[Recipe], recipes_stats: Tuple[RecipeStatsDict]
    ):
        """Set the summary statistics for all the summary comming from different scenarios."""
        benefit_charts, constraint_charts, cost_charts = self.get_summary_charts(
            recipes, recipes_stats
        )

        ben_panel = self.get_benefit_panels(benefit_charts)
        cost_panel = self.get_cost_panels(cost_charts)
        const_panel = self.get_constraint_panels(constraint_charts)

        # create an expansion panel to store everything
        ep = v.ExpansionPanels(children=[ben_panel, cost_panel, const_panel])
        ep.value = 1

        self.content.children = [ep]

        # hide the alert
        self.alert.reset()

        return self

    def reset(self):
        """Reset the dashboard to its initial state."""
        self.__init__(theme_toggle=self.theme_toggle)


class OverallDashboard(sw.Card):
    def __init__(self, theme_toggle=None):
        self.theme_toggle = theme_toggle
        self.class_ = "my-2"
        super().__init__()
        self.title = sw.CardTitle(children=[cm.dashboard.region.title])
        self.content = sw.CardText()
        self.alert = sw.Alert().add_msg(cm.dashboard.theme.disclaimer, "warning")

        self.children = [self.title, self.alert, self.content]

    def set_summary(self, recipes_stats: List[RecipeStatsDict]):
        """Set the summary statistics for all the summary comming from different scenarios."""
        logger.debug(
            f"OverallDashboard.set_summary, with theme_toggle: {self.theme_toggle}"
        )
        suitability_charts = get_suitability_charts(
            recipes_stats, theme_toggle=self.theme_toggle
        )

        # For the table, I need to display all of them in the same table
        suitability_table = get_summary_table(recipes_stats, "both")

        self.content.children = (
            suitability_charts + [suitability_table] + get_no_data_note(recipes_stats)
        )

        self.alert.reset()

    def reset(self):
        """Reset the dashboard to its initial state."""
        self.__init__(theme_toggle=self.theme_toggle)
