from typing import List, Literal

import ipyvuetify as v

from component.frontend.icons import icon
from component.message import cm
from component.parameter.gui_params import SUITABILITY_LEVELS
from component.types import RecipeStatsDict
from component.widget.buttons import IconBtn

DISPLAY_TYPES: list = ["absolute", "percentage", "both"]


def get_table_table_body(
    recipe_stats_list: List[RecipeStatsDict],
    suitability_levels,
    display_type: Literal["absolute", "percentage", "both"] = "both",
):
    # Collect all area names across all recipes. Drop ``None`` keys (legacy
    # recipes occasionally carry a custom layer with no ``name``) so the
    # sort below doesn't blow up on ``str < NoneType``.
    areas = set()
    for recipe_stats_dict in recipe_stats_list:
        for summary_stats in recipe_stats_dict.values():
            areas.update(k for k in summary_stats.keys() if k is not None)
    areas = sorted(areas)

    # Determine if we need to include the recipe name column
    include_recipe_column = len(recipe_stats_list) > 1

    # Create table body
    rows = []
    for area_name in areas:
        for recipe_stats_dict in recipe_stats_list:
            for recipe_name, summary_stats in recipe_stats_dict.items():
                area_data = summary_stats.get(area_name)
                if area_data is None:
                    continue

                # Map image to sum
                image_sums = {
                    v["image"]: v["sum"] for v in area_data["suitability"]["values"]
                }
                total_sum = sum(
                    image_sums.get(level, 0) for level in suitability_levels
                )

                # Create table cells
                tds = [v.Html(tag="td", children=[area_name], style_="width: 20%")]

                if include_recipe_column:
                    tds.append(
                        v.Html(
                            tag="td",
                            children=[recipe_name],
                            style_="width: 15%",
                        )
                    )

                for level in suitability_levels:
                    value = image_sums.get(level, 0)
                    if total_sum > 0:
                        percentage = (value / total_sum) * 100
                    else:
                        percentage = 0.0

                    if display_type == "absolute":
                        cell_content = f"{value:,.1f}"
                    elif display_type == "percentage":
                        cell_content = f"{percentage:.1f}%"
                    else:
                        cell_content = f"{value:,.1f} ({percentage:.1f}%)"
                    tds.append(
                        v.Html(
                            tag="td",
                            class_="text-right",
                            children=[cell_content],
                            style_=f"width: {80 / len(suitability_levels):.2f}%",
                        )
                    )
                row = v.Html(tag="tr", children=tds)
                rows.append(row)

    # Assemble the table
    return [v.Html(tag="tbody", children=rows)]


def get_summary_table(
    recipe_stats_list: List[RecipeStatsDict],
    display_type: Literal["absolute", "percentage", "both"] = "both",
):
    btn_switch = IconBtn(icon("swap-horizontal"), class_="ml-2")

    # Pre-sort the suitability levels
    suitability_levels = sorted(SUITABILITY_LEVELS.keys())

    # Determine if we need to include the recipe name column
    include_recipe_column = len(recipe_stats_list) > 1

    # Create table headers
    headers = [
        v.Html(
            tag="th", children=[cm.dashboard.region.table.header.area_name, btn_switch]
        )
    ]

    if include_recipe_column:
        headers.append(v.Html(tag="th", children=["Recipe Name"]))

    headers += [
        v.Html(
            tag="th",
            class_="text-right",
            children=[SUITABILITY_LEVELS[level]],
        )
        for level in suitability_levels
    ]
    header_row = v.Html(tag="tr", children=headers)
    w_header = [v.Html(tag="thead", children=[header_row])]

    w_body = get_table_table_body(recipe_stats_list, suitability_levels, display_type)

    table = v.SimpleTable(small=True, xs12=True, children=w_header + w_body)

    # Initialize display type index
    display_type_index = DISPLAY_TYPES.index(display_type)

    def toggle_display_type(widget, event, data):
        nonlocal display_type_index
        # Increment the index and loop back to 0 if it exceeds the length
        display_type_index = (display_type_index + 1) % len(DISPLAY_TYPES)
        new_display_type = DISPLAY_TYPES[display_type_index]

        w_body = get_table_table_body(
            recipe_stats_list, suitability_levels, new_display_type
        )
        table.children = w_header + w_body

    btn_switch.on_event("click", toggle_display_type)

    return table


def get_no_data_lines(
    recipe_stats_list: List[RecipeStatsDict], min_percent: float = 0.05
) -> List[str]:
    """One line per area listing the layers without data, largest share first."""
    lines = []
    multiple = len(recipe_stats_list) > 1
    for recipe_stats in recipe_stats_list:
        for recipe_name, areas in recipe_stats.items():
            for area_name, area_data in areas.items():
                layers = sorted(
                    (
                        (content["percent"], content["name"])
                        for content in (area_data.get("no_data") or {}).values()
                        if content["percent"] >= min_percent
                    ),
                    reverse=True,
                )
                if not layers:
                    continue
                label = f"{recipe_name} / {area_name}" if multiple else area_name
                text = ", ".join(f"{name} {pct:.1f}%" for pct, name in layers)
                lines.append(f"{label}: {text}")
    return lines


def get_no_data_note(recipe_stats_list: List[RecipeStatsDict]) -> List[v.Html]:
    """Small text block under the summary table; empty when every layer has data."""
    lines = get_no_data_lines(recipe_stats_list)
    if not lines:
        return []
    return [
        v.Html(
            tag="div",
            class_="text-caption mt-2",
            children=[v.Html(tag="div", children=[cm.dashboard.region.no_data])]
            + [v.Html(tag="div", children=[line]) for line in lines],
        )
    ]
