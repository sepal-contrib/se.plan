from component.scripts.colors import gradient

palettes = {"green": ["#EBFAF2", "#66c2a4", "#006d2c"]}
# palettes = {"green": ["#98FB98", "#32CD32", "#006400"]}

no_data_color = ["#353535"]  # the color used for values filtered by constraints
gradient_palette = gradient(levels=5, palette=palettes["green"])

# vizualisation parameters of the final_layer
layer_vis = {
    "min": 0,
    "max": 5,
    "palette": no_data_color + gradient_palette,
}

SUITABILITY_COLORS = {
    suit_code: suit_color
    for suit_code, suit_color in enumerate(gradient_palette + no_data_color, 1)
}
SUITABILITY_COLORS[7] = "#9e9e9e"  # kept by the constraints but not scored

MAP_NO_DATA_VALUE = 6
"""Value of kept but unscored land on the final map (dashboard class 7)."""

# final map: 0 removed land, 1-5 suitability, 6 no data. With 7 colours on
# 0-6 the stops of 0-5 are those of layer_vis, so the suitability colours stay.
suitability_map_vis = {
    "min": 0,
    "max": MAP_NO_DATA_VALUE,
    "palette": layer_vis["palette"] + [SUITABILITY_COLORS[7]],
}

# matplotlib viz_param but in GEE
# https://code.earthengine.google.com/?scriptPath=users%2Fgena%2Fpackages%3palettes
map_vis = {
    "gradient": {
        "min": 0,
        "max": 10,
        "palette": [
            "#440154",
            "#433982",
            "#30678D",
            "#218F8B",
            "#36B677",
            "#8ED542",
            "#FDE725",
        ],
    },
    "binary": {
        "min": 0,
        "max": 1,
        "palette": ["#440154", "#FDE725"],
        "names": ["Masked", "Valid"],
    },
}


# the vizaulization paramters for aoi
aoi_style = {  # default styling of the layer
    "stroke": True,
    "color": "black",
    "weight": 1,
    "opacity": 1,
    "fill": True,
    "fillColor": "black",
    "fillOpacity": 0.05,
}

PLOT_COLORS = {
    "opportunity_cost": {"light": "#4CAF50", "dark": "#4CAF50"},
    "implementation_cost": {"light": "#2196F3", "dark": "#2196F3"},
}

benefit_theme_colors = {
    "carbon_seq": "#455a64",
    "local": "#e65100",
    "wood": "#6d4c41",
    "bii": "#2e7d32",
    "custom": "#5e35b1",
}
"""Tag colour of each benefit group in the questionnaire (white text on it)."""
