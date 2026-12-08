"""UI component widget to compare different scenarios."""

import asyncio
import logging
from copy import deepcopy
from typing import List, Literal

import ipyvuetify as v
from ipyleaflet import SplitMapControl
from sepal_ui import sepalwidgets as sw
from sepal_ui.mapping import SepalMap
from sepal_ui.scripts.gee_interface import GEEInterface
from sepal_ui.scripts.gee_task import GEETask
from sepal_ui.scripts.sepal_client import SepalClient
from traitlets import Dict as Dict
from traitlets import Int

from component import parameter as cp
from component.frontend.icons import icon
from component.model.recipe import Recipe
from component.scripts import gee
from component.scripts.aoi_geometry import _aoi_bbox
from component.scripts.statistics import (
    check_coverage_async,
    get_summary_statistics_async,
)
from component.scripts.validation import are_comparable, validate_scenarios_recipes
from component.tile.dashboard_components import DashboardDialog
from component.types import RecipeInfo, RecipePaths
from component.widget.alert_state import Alert
from component.widget.base_dialog import BaseDialog
from component.widget.buttons import IconBtn
from component.widget.custom_widgets import RecipeInput, TableIcon, TextBtn

log = logging.getLogger("SEPLAN.scenarios_dialog")


class CompareScenariosDialog(BaseDialog):
    """Dialog to compare multiple scenarios from recipes."""

    def __init__(
        self,
        type_: Literal["map", "chart"],
        map_: SepalMap = None,
        alert: Alert = None,
        main_recipe: Recipe = None,
        trashable: bool = False,
        increaseable: bool = False,
        limit: int = 2,
        gee_interface: GEEInterface = None,
        sepal_session: SepalClient = None,
        dashboard_dialog: DashboardDialog = None,
    ):
        super().__init__()

        self._tasks: dict[str, GEETask] = {}
        self.gee_interface = gee_interface
        self.sepal_session = sepal_session
        self.map_ = map_
        self.alert = alert or Alert()
        self.dashboard_dialog = dashboard_dialog

        log.debug("Creating a CompareScenariosDialog")

        if type_ == "chart":
            trashable = True
            increaseable = True
            limit = 5

        # Map comparison requires a map
        if type_ == "map" and not map_:
            raise ValueError("A map must be provided to compare maps.")

        # Create UI elements for up to 2 scenario inputs
        self.scenario_inputs = ScenarioInputs(
            main_recipe=main_recipe if main_recipe else None,
            limit=limit,
            trashable=trashable,
            increaseable=increaseable,
            sepal_session=self.sepal_session,
        )
        self.btn_compare_map = sw.TaskButton("Compare maps", small=True)
        self.btn_compare_stat = sw.TaskButton("Compare statistics", small=True)

        self.btn_cancel = TextBtn("Cancel", outlined=True)

        # Assemble the layout
        scenario_inputs_layout = v.Layout(
            children=[self.scenario_inputs], class_="pa-0 ma-0"
        )

        self.actions = sw.CardActions(children=[])
        self.children = [
            v.Card(
                attributes={"id": "card_content"},
                class_="ma-0 ",
                children=[
                    sw.CardTitle(children=["Compare Scenarios"]),
                    sw.CardText(children=[scenario_inputs_layout]),
                    self.actions,
                ],
            )
        ]

        # Always show both buttons
        self.actions.children = [
            sw.Spacer(),
            self.btn_compare_map,
            self.btn_compare_stat,
            self.btn_cancel,
        ]

        # Disable map comparison if no map is provided
        if not self.map_:
            self.btn_compare_map.disabled = True

        # Configure TaskButtons
        self._configure_map_comparison()
        self._configure_statistics_comparison()
        self.btn_cancel.on_event("click", self.close_dialog)

    def close_dialog(self, *args):
        """Close the dialog and cancel any running tasks."""
        self.btn_compare_map._on_cancel()
        self.btn_compare_stat._on_cancel()

        super().close_dialog()

    def _configure_map_comparison(self):
        """Configure the map comparison TaskButton."""

        def create_map_comparison_task():
            return self.gee_interface.create_task(
                func=self._get_maps_with_recipes,
                key="compare_maps",
                on_error=lambda x: self.alert.add_msg(
                    f"Failed to add layer. {x}", type_="error"
                ),
            )

        self.btn_compare_map.configure(task_factory=create_map_comparison_task)

    async def _get_maps_with_recipes(self):
        """Get maps for comparison by first reading recipes."""
        map_ = self.map_
        map_.clean_map()

        folder = await self.gee_interface.get_folder_async()
        recipes = await self.read_recipes_async(folder=folder)
        # Assert that there must be only two recipes for map comparison
        assert len(recipes) == 2, "Only two recipes can be compared on maps."
        map_results, bounds_result = await self.get_maps(recipes)

        # Read the recipes for layer names
        recipes = await self.read_recipes_async()

        # Use the bounds to center the map
        coords = bounds_result
        map_.zoom_bounds((*coords[0], *coords[2]))

        layers = []

        for i, map_id_dict in enumerate(map_results):
            map_name = recipes[i].get_recipe_name()
            log.debug(f"Map ID dict: {map_id_dict}")
            layers.append(gee.create_layer(map_id_dict, map_name, True))

        layer_control = SplitMapControl(left_layer=layers[0], right_layer=layers[1])
        map_.add(layer_control)

        self.close_dialog()

    def _configure_statistics_comparison(self):
        """Configure the statistics comparison TaskButton."""

        def create_statistics_comparison_task():
            return self.gee_interface.create_task(
                func=self._get_statistics_with_recipes,
                key="compare_statistics",
                on_error=lambda x: self.alert.add_msg(
                    f"Failed to compute statistics. {x}", type_="error"
                ),
            )

        self.btn_compare_stat.configure(
            task_factory=create_statistics_comparison_task,
        )

    async def _get_statistics_with_recipes(self):
        """Get statistics for comparison by first reading recipes."""
        recipes = await self.read_recipes_async()
        recipe_summary_stats = await self.get_all_summary_statistics(recipes)

        self.dashboard_dialog.set_results(recipe_summary_stats, recipes)

        # Close the dialog
        self.close_dialog()

    def validate_scenarios(self):
        """Validate that all selected scenarios have the same AOI."""
        # First validate that all of them are valid
        validate_scenarios_recipes(self.scenario_inputs.recipe_paths)
        are_comparable(self.scenario_inputs.recipe_paths, self.sepal_session)

    async def read_recipes_async(self, folder=None) -> List[Recipe]:
        """Load the recipes from the recipe paths."""
        recipes = []
        self.validate_scenarios()

        # Resolve the GEE assets folder up-front on the loop. Without it, the
        # Recipe() constructor below reaches pysepal's AoiModel.__init__, which
        # falls back to the *blocking* gee_interface.get_folder(). Since this
        # coroutine runs on the GEE event-loop thread, that blocking call trips
        # pysepal's deadlock guard. Passing a resolved folder skips that branch.
        if folder is None and self.gee_interface is not None:
            folder = await self.gee_interface.get_folder_async()

        for _, recipe_data in self.scenario_inputs.recipe_paths.items():
            recipe_path = recipe_data["path"]
            recipe = Recipe(
                sepal_session=self.sepal_session,
                gee_interface=self.gee_interface,
                folder=folder,
            )
            await recipe.load_async(recipe_path)
            recipes.append(recipe)

        return recipes

    def read_recipes(self, folder=None) -> List[Recipe]:
        """Load the recipes from the recipe paths."""
        recipes = []
        self.validate_scenarios()

        for _, recipe_data in self.scenario_inputs.recipe_paths.items():
            recipe_path = recipe_data["path"]
            recipe = Recipe(
                sepal_session=self.sepal_session,
                gee_interface=self.gee_interface,
                folder=folder,
            )
            recipe.load(recipe_path)
            recipes.append(recipe)

        return recipes

    async def get_maps(self, recipes):
        """Get map IDs for the recipes asynchronously."""
        maps = [recipe.seplan.get_suitability_map() for recipe in recipes]
        warnings = await asyncio.gather(
            *[
                check_coverage_async(self.gee_interface, recipe.seplan)
                for recipe in recipes
            ]
        )
        show_scenario_warnings(self.alert, recipes, warnings)

        # Get map IDs for both recipes
        map_tasks = [
            self.gee_interface.get_map_id_async(map_, cp.suitability_map_vis)
            for map_ in maps
        ]

        # Get the bounds for centering the map (using the first recipe's AOI)
        bounds_task = self.gee_interface.get_info_async(
            _aoi_bbox(recipes[0].seplan_aoi.feature_collection).coordinates().get(0)
        )

        # Combine all tasks
        all_tasks = map_tasks + [bounds_task]

        results = await asyncio.gather(*all_tasks, return_exceptions=True)

        # Separate map results from bounds result
        map_results = results[:-1]
        bounds_result = results[-1]

        return map_results, bounds_result

    async def get_all_summary_statistics(self, recipes):
        """Get summary statistics for all recipes asynchronously."""
        warnings = [None] * len(recipes)

        def warn(i):
            return lambda warning: warnings.__setitem__(i, warning)

        tasks = [
            get_summary_statistics_async(self.gee_interface, recipe, warn(i))
            for i, recipe in enumerate(recipes)
        ]

        results = await asyncio.gather(*tasks, return_exceptions=True)
        show_scenario_warnings(self.alert, recipes, warnings)

        # set_results expects statistics only: surface the recipe's own message
        for result in results:
            if isinstance(result, BaseException):
                raise result

        return results

    def set_stats_content(self, overall_dashboard=None, theme_dashboard=None):
        """Set the content of the statistics dashboard."""
        self.overall_dashboard = overall_dashboard
        self.theme_dashboard = theme_dashboard


class ScenarioInputs(sw.Layout):
    """Returns a widget that can add dinamically fileInputs."""

    recipe_paths: RecipePaths = Dict({}).tag(sync=True)
    """Dicionary of recipe paths."""

    idx = Int(0).tag(sync=True)

    limited_reached = Int(0).tag(sync=True)
    "will be increased when user tries to add more inputs than the limit."

    def __init__(
        self,
        main_recipe: Recipe = None,
        limit=2,
        trashable=False,
        increaseable=False,
        sepal_session=None,
    ):

        self.class_ = "d-block"
        self.recipe_limit = limit
        self.sepal_session = sepal_session

        super().__init__()

        # Add btn
        btn_add = IconBtn(icon("plus"), color="primary", class_="mr-2")
        btn_add.on_event("click", self.add_input)
        main_recipe = self.get_input_row(trashable=trashable, main_recipe=main_recipe)

        action_header = sw.Html(
            tag="th",
            children=[v.Layout(children=["Action"])],
            style_="text-align: center;",
        )
        file_input_header = sw.Html(
            tag="th",
            style_="text-align: center;",
            children=[
                v.Layout(
                    children=["Recipe", v.Spacer(), btn_add if increaseable else ""]
                )
            ],
        )

        headers = sw.Html(
            tag="tr",
            children=(
                [action_header, file_input_header] if trashable else [file_input_header]
            ),
        )

        self.tbody = sw.Html(
            attributes={"id": "tbody"},
            tag="tbody",
            children=[main_recipe, self.get_input_row(trashable=trashable)],
        )
        self.table = sw.SimpleTable(
            dense=False,
            children=[
                sw.Html(tag="thead", children=[headers]),
                self.tbody,
            ],
        )

        self.children = [self.table]

    def get_limit(self) -> int:
        """Count the number of inputs in the widget and return the number of inputs left."""
        return self.recipe_limit - len(self.recipe_paths)

    def add_input(self, *args):
        """Add a new input row to the widget."""
        if self.get_limit() > 0:
            self.tbody.children = self.tbody.children + [self.get_input_row()]

        else:
            self.limited_reached += 1

    def get_id_name(self, idx: int) -> str:
        """Get the name of the input based on the index."""
        return "recipe_path_" + str(idx)

    def remove_input_row(self, input_id: int):
        """Remove and dispose the a given file input."""
        row_to_remove = self.get_children(attr="id", value=input_id)

        if row_to_remove:
            # Unobserve the input
            remove_btn, file_input = row_to_remove[0].children
            file_input.unobserve(self.update_recipe_paths, "v_model")
            remove_btn.unobserve(self.remove_input_row, "click")

            # Remove the recipe path, I need to reassign the dictionary
            self.recipe_paths = {
                key: value
                for key, value in self.recipe_paths.items()
                if key != input_id
            }

            # Remove the row from the children
            self.tbody.children = [
                child for child in self.tbody.children if child != row_to_remove[0]
            ]

    def get_input_row(self, trashable=True, main_recipe: Recipe = None) -> v.Html:
        """Get a new file input."""
        row_id = self.get_id_name(self.idx)

        if trashable:

            remove_btn = TableIcon(
                icon("trash-can"), name="trash", small=False, disabled=True
            )
            remove_btn_td = sw.Html(
                style_="width: 65px", tag="td", children=[remove_btn]
            )

            # Only allow to remove the row if there are more than three rows
            if len(self.recipe_paths) >= 2:
                remove_btn.disabled = False
                remove_btn.on_event(
                    "click", lambda *args: self.remove_input_row(row_id)
                )

        file_input = RecipeInput(
            main_recipe=main_recipe,
            sepal_session=self.sepal_session,
            attributes={"id": row_id},
        )
        file_input.observe(self.update_recipe_paths, ["v_model", "valid"])
        file_input_td = sw.Html(tag="td", children=[file_input])

        # Set the structure of the recipe_paths
        row_info: RecipeInfo = {"path": file_input.v_model, "valid": False}
        self.recipe_paths.setdefault(row_id, row_info)
        self.idx += 1

        return sw.Html(
            tag="tr",
            style_="width: 65px; text-align: center; vertical-align: middle;",
            attributes={"id": row_id},
            children=[remove_btn_td, file_input_td] if trashable else [file_input_td],
        )

    def update_recipe_paths(self, change: dict):
        """Update the list of recipe paths."""
        recipe_id: str = change["owner"].attributes["id"]
        value_name = "path" if change["name"] == "v_model" else "valid"
        value = change["new"]

        tmp_recipe_paths = deepcopy(self.recipe_paths)

        # Update the appropriate value
        tmp_recipe_paths[recipe_id][value_name] = value

        self.recipe_paths = tmp_recipe_paths


def show_scenario_warnings(alert: Alert, recipes: List[Recipe], warnings) -> None:
    """Show the coverage warning of each scenario, named after it."""
    messages = [
        f"{recipe.get_recipe_name()}: {warning}"
        for recipe, warning in zip(recipes, warnings)
        if warning
    ]
    for i, message in enumerate(messages):
        if i == 0:
            alert.add_msg(message, type_="warning")
        else:
            alert.append_msg(message, type_="warning")
