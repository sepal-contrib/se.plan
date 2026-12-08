from typing import Dict, List, Literal, Tuple, TypedDict, Union

from ipecharts import EChartsWidget


class MeanStatsValues(TypedDict):
    """The values returned by get_image_mean function benefit theme."""

    mean: float
    max: float
    min: float


class MeanStatsDict(TypedDict):
    """A dictionary to hold the statistics from get_image_mean function for benefit theme."""

    total: float
    values: MeanStatsValues


class PercentageStatsValues(TypedDict):
    """The values returned by get_image_percent_cover_pixelarea function for constraint."""

    percent: float


class PercentageStatsDict(TypedDict):
    """A dictionary that holds the result of get_image_percent_cover_pixelarea."""

    total: float
    values: PercentageStatsValues


class SumStatsValues(TypedDict):
    """The values returned by get_image_sum function for costs theme."""

    sum: float


class SumStatsDict(TypedDict):
    """The values returned by get_image_sum function for costs theme."""

    total: List[float]
    values: SumStatsValues


class SuitabilityLevel(TypedDict):
    """The suitability level for a given area."""

    image: Literal[1, 2, 3, 4, 5, 6]
    sum: float


class SuitabilityDict(TypedDict):
    """The data of the suitability theme for a given area."""

    total: float
    values: List[SuitabilityLevel]


class NoDataStats(TypedDict):
    """Share of the restoration sites where a layer has no data."""

    name: str
    percent: float


class AreaStats(TypedDict):
    """The data structure for the summary statistics of a given area."""

    benefit: List[Dict[str, MeanStatsDict]]
    constraint: List[Dict[str, PercentageStatsDict]]
    cost: List[Dict[str, SumStatsDict]]

    suitability: SuitabilityDict
    no_data: Dict[str, NoDataStats]
    color: str


SummaryStatsDict = Dict[str, AreaStats]
"""The result of running get_summary_statistics script on a given seplan_model

The key is the sub area id and the value is the AreaStats for that area.
"""

RecipeStatsDict = Dict[str, SummaryStatsDict]
"""The result of running get_summary_statistics script on a given recipe
The key is the recipe name and the value is the SummaryStatsDict for that recipe."""


# Parsed layer stats
class ParsedLayer(TypedDict):
    """A dictionary of the statistics for a given layer."""

    values: List[float]
    color: str
    total: List[float]


ParsedLayerStats = Dict[str, ParsedLayer]
"""The result of parsing a SummaryStatsDict for a given layer."""


# Data returned from the models get_layer_data method
class ModelLayerData(TypedDict):
    """The data returned from a Benefit, Cost or Constraint model."""

    id: str
    """The unique identifier of the layer."""
    name: str
    asset: str
    desc: str
    unit: str


class BenefitLayerData(ModelLayerData):
    """The data returned from a Benefit model."""

    theme: str
    weight: float


class ConstraintLayerData(ModelLayerData):
    """The data returned from a Constraint model."""

    value: float
    data_type: Literal["binary", "categorical", "continuous"]


class CostLayerData(ModelLayerData):
    """The data returned from a Cost model."""


# For scenarios.py
class RecipeInfo(TypedDict):
    """A dictionary to hold the information of a recipe."""

    path: str
    valid: bool


RecipePaths = Dict[str, RecipeInfo]
"Where the key is the recipe id in the Widget and the value is the path and valid."


# Set the default structure, based on the type
BenefitChartsData = Dict[str, List[Tuple[str, BenefitLayerData, EChartsWidget]]]
"""Where the key is the layer_id and the value is a tuple with the recipe name, the layer data and the echarts widget"""

ConstraintChartsData = Dict[
    str, List[Tuple[str, ConstraintLayerData, List[float], List[str]]]
]
"""Where the key is the layer_id and the value is a list of tuple with the recipe name, the layer data, the values and the colors"""

CostChartData = Dict[
    Literal["cost_layers", "no_cost_recipes"],
    Union[List[Tuple[str, Tuple[CostLayerData], EChartsWidget]], List[str]],
]
"""Under "cost_layers", a tuple per recipe with its name, the data of all its cost layers and the echarts widget; under "no_cost_recipes", the names of the recipes without a cost layer."""
