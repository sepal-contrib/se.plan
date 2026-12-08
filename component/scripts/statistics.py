import asyncio
import logging
from typing import Callable, Dict, List, Optional, Tuple

import ee
from sepal_ui.scripts.gee_interface import GEEInterface

from component.message import cm
from component.model.recipe import Recipe
from component.scripts.aoi_geometry import _aoi_bbox
from component.scripts.seplan import reduce_constraints
from component.types import (
    MeanStatsDict,
    MeanStatsValues,
    PercentageStatsDict,
    RecipeStatsDict,
    SumStatsDict,
)

logger = logging.getLogger("SEPLAN")

STATS_SCALE_M = 100
"""Scale (in meters) used by every reduceRegion in this module. The dashboard
CSV export reads this constant to report the actual computation scale."""

NO_DATA_SCALE_M = 1000
"""Scale (in meters) of the per-layer no-data shares: the method's ~1 km grid
is precise enough for a share, at a hundredth of the 100 m cost."""

CONFIRM_MAX_PIXELS = 1e9
"""Pixel budget of the 100 m check that confirms a stop: past it (areas over
about 10 million km²), Earth Engine coarsens the grid."""


def _reduce_region_aoi(image: ee.Image, aoi, **reduce_kwargs) -> ee.Dictionary:
    """``reduceRegion`` over an AOI without dissolving it.

    Reducing over ``aoi.geometry()`` can exceed EE's 2M-edge limit for dense
    AOIs. Clip the image to the AOI and reduce over its bounding box instead —
    masked pixels don't contribute, so the result matches the exact polygon.
    """
    return image.clip(aoi).reduceRegion(geometry=_aoi_bbox(aoi), **reduce_kwargs)


def is_main_aoi(main_aoi_name, aoi_name) -> bool:
    """Check if the aoi is the main aoi."""
    return main_aoi_name == aoi_name


async def get_summary_statistics_async(
    gee_interface: GEEInterface,
    recipe: Recipe,
    on_warning: Optional[Callable[[str], None]] = None,
) -> RecipeStatsDict:
    """Returns summary statistics using seplan inputs with automatic fallback.

    The statistics will be later parsed to be displayed in the dashboard.

    This function first attempts sequential AOI processing. If it encounters a 429 error
    (Too many concurrent aggregations), it automatically falls back to a batched processing
    approach that processes statistics in smaller chunks.

    Args:
        gee_interface: The GEE interface for async operations
        recipe: The recipe to compute statistics for
        on_warning: receives the coverage warning, if any

    """
    # Without a saved recipe, the computing functions give the error. Build the
    # index first so that its validation errors come before the coverage check.
    if recipe and recipe.recipe_session_path:
        recipe.seplan.get_constraint_index()
        warning = await check_coverage_async(gee_interface, recipe.seplan)
        if warning and on_warning:
            on_warning(warning)

    try:
        return await _get_summary_statistics_sequential(gee_interface, recipe)
    except Exception as e:
        error_msg = str(e).lower()

        if (
            "429" in error_msg
            or "concurrent aggregation" in error_msg
            or "resource_exhausted" in error_msg
        ):
            logger.warning(
                "Hit concurrent aggregation limit with sequential processing. "
                "Falling back to batched processing with smaller chunks..."
            )
            return await _get_summary_statistics_batched(
                gee_interface, recipe, batch_size=2
            )
        else:
            raise


async def _get_summary_statistics_sequential(
    gee_interface: GEEInterface, recipe: Recipe
) -> RecipeStatsDict:
    """Sequential AOI processing (standard approach).

    Processes each AOI sequentially to avoid overwhelming GEE with concurrent operations.
    This is the primary method that should work for most cases.
    """
    if not recipe:
        raise ValueError("There is no recipe to get statistics from.")

    if not recipe.recipe_session_path:
        raise ValueError(
            "You can only export the dashboard data for the current recipe, load or create a recipe first in the recipe section"
        )

    seplan_model = recipe.seplan
    recipe_name = recipe.get_recipe_name()

    # Get all inputs from the model
    main_ee_features, secondary_ee_features = seplan_model.aoi_model.get_ee_features()
    main_ee_name = list(main_ee_features.keys())[0]

    ee_features = {**main_ee_features, **secondary_ee_features}

    # get list of benefits and names. This is used to get statistics.
    benefit_list = seplan_model.get_benefits_list()

    # List of masked out constraints and names
    constraint_list = seplan_model.get_masked_constraints_list()

    # Extract only the image from the constraint list and reduce to single mask
    mask_out_areas = reduce_constraints(constraint_list)

    # List of normalized costs and names
    cost_list = seplan_model.get_costs_list()

    # Get the restoration suitability index
    wlc_out = seplan_model.get_constraint_index()
    sites = seplan_model.get_restoration_sites()
    no_data_layers = seplan_model.get_no_data_layers()

    # Log computation details for debugging
    logger.info(
        f"Computing statistics for {len(ee_features)} AOI(s) with "
        f"{len(benefit_list)} benefit(s), {len(cost_list)} cost(s), "
        f"{len(constraint_list)} constraint(s)"
    )

    # Process each AOI sequentially to avoid concurrent aggregation limits
    # This prevents "Too many concurrent aggregations" errors with many layers
    result = {recipe_name: {}}

    for aoi_name, data in ee_features.items():
        logger.debug(f"Computing statistics for AOI: {aoi_name}")

        # Build the computation graph for this AOI
        aoi_dict = ee.Dictionary(
            {
                "suitability": get_image_stats(
                    wlc_out, mask_out_areas, data["ee_feature"]
                ),
                "benefit": [
                    get_image_mean(
                        image,
                        data["ee_feature"],
                        mask_out_areas,
                        name,
                        is_main_aoi(main_ee_name, aoi_name),
                    )
                    for image, name in benefit_list
                ],
                "cost": [
                    get_image_sum(image, data["ee_feature"], mask_out_areas, name)
                    for image, name in cost_list
                ],
                "constraint": [
                    get_image_percent_cover_pixelarea(image, data["ee_feature"], name)
                    for image, name in constraint_list
                ],
                "no_data": get_layers_no_data(
                    no_data_layers, data["ee_feature"], sites
                ),
                "color": data["color"],
            }
        )

        # Process this AOI's statistics (one AOI at a time)
        result[recipe_name][aoi_name] = await gee_interface.get_info_async(aoi_dict)
        logger.debug(f"Completed statistics for AOI: {aoi_name}")

    logger.info(f"Successfully computed statistics for all {len(ee_features)} AOI(s)")
    return result


async def _get_summary_statistics_batched(
    gee_interface: GEEInterface, recipe: Recipe, batch_size: int = 3
) -> RecipeStatsDict:
    """Batched parallel processing fallback for very complex recipes.

    This method processes statistics in controlled parallel batches. Instead of running
    all operations at once or one-by-one, it runs a limited number concurrently (batch_size).
    This balances speed and reliability by staying under GEE's concurrent operation limits.

    Args:
        gee_interface: The GEE interface for async operations
        recipe: The recipe to compute statistics for
        batch_size: Number of operations to run concurrently per batch (default: 3)

    Returns:
        RecipeStatsDict with all computed statistics
    """
    if not recipe:
        raise ValueError("There is no recipe to get statistics from.")

    if not recipe.recipe_session_path:
        raise ValueError(
            "You can only export the dashboard data for the current recipe, load or create a recipe first in the recipe section"
        )

    seplan_model = recipe.seplan
    recipe_name = recipe.get_recipe_name()

    # Get all inputs from the model
    main_ee_features, secondary_ee_features = seplan_model.aoi_model.get_ee_features()
    main_ee_name = list(main_ee_features.keys())[0]

    ee_features = {**main_ee_features, **secondary_ee_features}

    # get list of benefits and names
    benefit_list = seplan_model.get_benefits_list()

    # List of masked out constraints and names
    constraint_list = seplan_model.get_masked_constraints_list()

    # Extract only the image from the constraint list and reduce to single mask
    mask_out_areas = reduce_constraints(constraint_list)

    # List of normalized costs and names
    cost_list = seplan_model.get_costs_list()

    # Get the restoration suitability index
    wlc_out = seplan_model.get_constraint_index()
    sites = seplan_model.get_restoration_sites()
    no_data_layers = seplan_model.get_no_data_layers()

    logger.info(
        f"[BATCHED MODE] Computing statistics for {len(ee_features)} AOI(s) with "
        f"{len(benefit_list)} benefit(s), {len(cost_list)} cost(s), "
        f"{len(constraint_list)} constraint(s) - parallel batch size: {batch_size}"
    )

    # Process each AOI separately to reduce concurrent operations
    result = {recipe_name: {}}

    for aoi_name, data in ee_features.items():
        logger.debug(f"[BATCHED] Processing AOI: {aoi_name}")

        aoi_result = {
            "suitability": None,
            "benefit": [],
            "cost": [],
            "constraint": [],
            "color": data["color"],
        }

        # Process suitability first
        suitability_dict = get_image_stats(wlc_out, mask_out_areas, data["ee_feature"])
        aoi_result["suitability"] = await gee_interface.get_info_async(suitability_dict)

        # Process benefits in parallel batches
        if benefit_list:
            logger.debug(
                f"[BATCHED] Processing {len(benefit_list)} benefits in parallel batches of {batch_size}"
            )
            for i in range(0, len(benefit_list), batch_size):
                batch = benefit_list[i : i + batch_size]

                # Create all tasks for this batch
                tasks = []
                for image, name in batch:
                    benefit_dict = get_image_mean(
                        image,
                        data["ee_feature"],
                        mask_out_areas,
                        name,
                        is_main_aoi(main_ee_name, aoi_name),
                    )
                    tasks.append(gee_interface.get_info_async(benefit_dict))

                batch_results = await asyncio.gather(*tasks, return_exceptions=True)

                for idx, batch_res in enumerate(batch_results):
                    if isinstance(batch_res, Exception):
                        _, name = batch[idx]
                        logger.error(
                            f"[BATCHED] Failed to process benefit '{name}': {batch_res}"
                        )
                        error_msg = str(batch_res).lower()
                        if "429" in error_msg or "resource_exhausted" in error_msg:
                            raise batch_res
                        aoi_result["benefit"].append(
                            {name: {"values": {}, "total": [0], "error": str(batch_res)}}
                        )
                    else:
                        aoi_result["benefit"].append(batch_res)

                logger.debug(
                    f"[BATCHED] Completed benefit batch {i//batch_size + 1} ({len(batch)} items)"
                )

        if cost_list:
            logger.debug(
                f"[BATCHED] Processing {len(cost_list)} costs in parallel batches of {batch_size}"
            )
            for i in range(0, len(cost_list), batch_size):
                batch = cost_list[i : i + batch_size]

                tasks = []
                for image, name in batch:
                    cost_dict = get_image_sum(
                        image, data["ee_feature"], mask_out_areas, name
                    )
                    tasks.append(gee_interface.get_info_async(cost_dict))

                batch_results = await asyncio.gather(*tasks, return_exceptions=True)

                for idx, batch_res in enumerate(batch_results):
                    if isinstance(batch_res, Exception):
                        _, name = batch[idx]
                        logger.error(
                            f"[BATCHED] Failed to process cost '{name}': {batch_res}"
                        )
                        error_msg = str(batch_res).lower()
                        if "429" in error_msg or "resource_exhausted" in error_msg:
                            raise batch_res
                        aoi_result["cost"].append(
                            {name: {"values": {}, "total": [0], "error": str(batch_res)}}
                        )
                    else:
                        aoi_result["cost"].append(batch_res)

                logger.debug(
                    f"[BATCHED] Completed cost batch {i//batch_size + 1} ({len(batch)} items)"
                )

        if constraint_list:
            logger.debug(
                f"[BATCHED] Processing {len(constraint_list)} constraints in parallel batches of {batch_size}"
            )
            for i in range(0, len(constraint_list), batch_size):
                batch = constraint_list[i : i + batch_size]

                tasks = []
                for image, name in batch:
                    constraint_dict = get_image_percent_cover_pixelarea(
                        image, data["ee_feature"], name
                    )
                    tasks.append(gee_interface.get_info_async(constraint_dict))

                batch_results = await asyncio.gather(*tasks, return_exceptions=True)

                for idx, batch_res in enumerate(batch_results):
                    if isinstance(batch_res, Exception):
                        _, name = batch[idx]
                        logger.error(
                            f"[BATCHED] Failed to process constraint '{name}': {batch_res}"
                        )
                        error_msg = str(batch_res).lower()
                        if "429" in error_msg or "resource_exhausted" in error_msg:
                            raise batch_res
                        aoi_result["constraint"].append(
                            {name: {"values": {}, "total": [0], "error": str(batch_res)}}
                        )
                    else:
                        aoi_result["constraint"].append(batch_res)

                logger.debug(
                    f"[BATCHED] Completed constraint batch {i//batch_size + 1} ({len(batch)} items)"
                )

        try:
            aoi_result["no_data"] = await gee_interface.get_info_async(
                get_layers_no_data(no_data_layers, data["ee_feature"], sites)
            )
        except Exception as e:
            error_msg = str(e).lower()
            if "429" in error_msg or "resource_exhausted" in error_msg:
                raise
            logger.error(f"[BATCHED] Failed to compute no-data shares: {e}")
            aoi_result["no_data"] = {}

        result[recipe_name][aoi_name] = aoi_result
        logger.debug(f"[BATCHED] Completed AOI: {aoi_name}")

    logger.info(
        f"[BATCHED MODE] Successfully computed statistics for all {len(ee_features)} AOI(s)"
    )
    return result


def get_layers_no_data(
    layers: List[Tuple[ee.Image, str, str]],
    aoi,
    sites: Optional[ee.Image],
) -> ee.Dictionary:
    """Percent of the potential restoration sites of the AOI where each layer has no data.

    Cells outside a layer's footprint count as no data.
    """
    if not layers:
        return ee.Dictionary({})

    flags = ee.Image.cat(
        [
            image.select(0).mask().eq(0).unmask(1, False).rename(f"b{i}")
            for i, (image, _, _) in enumerate(layers)
        ]
    )
    if sites is not None:
        flags = flags.updateMask(sites)

    means = _reduce_region_aoi(
        flags,
        aoi,
        reducer=ee.Reducer.mean(),
        scale=NO_DATA_SCALE_M,
        maxPixels=1e12,
    )

    return ee.Dictionary(
        {
            layer_id: {
                "name": name,
                # null when the AOI has no restoration site
                "percent": ee.Number(
                    ee.Algorithms.If(means.get(f"b{i}"), means.get(f"b{i}"), 0)
                ).multiply(100),
            }
            for i, (_, layer_id, name) in enumerate(layers)
        }
    )


SPARSE_COVERAGE = 0.5
"""A benefit or cost layer with data on a smaller share of the sites gets a warning."""


def get_layers_coverage(
    layers: List[Tuple[ee.Image, str, str]],
    aoi,
    sites: Optional[ee.Image],
    scale: int = NO_DATA_SCALE_M,
    max_pixels: float = 1e7,
) -> ee.Dictionary:
    """Share (0-1) of the AOI's restoration sites where the layers have data.

    ``layers`` maps each layer id to its share, ``all`` is the share where every
    layer has data. The shares are null when the AOI has no restoration site.
    Without ``sites``, the whole AOI counts. Cells outside a layer's footprint
    count as no data.
    """
    if not layers:
        return ee.Dictionary({"layers": {}})

    flags = ee.Image.cat(
        [
            image.select(0).mask().gt(0).rename(f"b{i}")
            for i, (image, _, _) in enumerate(layers)
        ]
    )
    flags = flags.addBands(flags.reduce(ee.Reducer.min()).rename("all"))
    if sites is not None:
        flags = flags.updateMask(sites)

    # A share is precise enough on a coarser grid: bestEffort keeps large
    # areas fast.
    shares = _reduce_region_aoi(
        flags,
        aoi,
        reducer=ee.Reducer.mean(),
        scale=scale,
        bestEffort=True,
        maxPixels=max_pixels,
    )

    return ee.Dictionary(
        {
            "layers": {
                layer_id: shares.get(f"b{i}")
                for i, (_, layer_id, _) in enumerate(layers)
            },
            "all": shares.get("all"),
        }
    )


def _has_zero_coverage(coverage: dict) -> bool:
    """Whether a coverage result would stop the computation."""
    shares = [
        *coverage["sites"]["layers"].values(),
        *coverage["index"]["layers"].values(),
        coverage["index"].get("all"),
    ]
    return any(share == 0 for share in shares)


async def check_coverage_async(gee_interface: GEEInterface, seplan) -> Optional[str]:
    """Stop when the index would be empty, warn when it would be mostly empty.

    One benefit or cost without data masks the index on every site. Benefits and
    costs are checked on the restoration sites; the layers that set the sites
    are checked on the whole AOI.

    Returns:
        A warning naming the benefit and cost layers without data on most sites,
        or None.

    Raises:
        ValueError: when the sites layer has no data over the AOI, when a
            benefit or cost layer has no data on the sites, or when no site has
            data in every benefit and cost layer.
    """
    aoi = seplan.aoi_model.feature_collection
    if not aoi:
        raise ValueError(cm.map.error.no_aoi)

    sites_layers = seplan.get_sites_layers()
    index_layers = seplan.get_index_layers()
    if not sites_layers and not index_layers:
        return None

    def request(scale: int, max_pixels: float):
        return gee_interface.get_info_async(
            ee.Dictionary(
                {
                    "sites": get_layers_coverage(
                        sites_layers, aoi, None, scale, max_pixels
                    ),
                    "index": get_layers_coverage(
                        index_layers,
                        aoi,
                        seplan.get_restoration_sites(),
                        scale,
                        max_pixels,
                    ),
                }
            )
        )

    coverage = await request(NO_DATA_SCALE_M, 1e7)
    if _has_zero_coverage(coverage):
        # Data thinner than the coarse grid can fall between its cell centres:
        # confirm a stop on the grid of the statistics.
        coverage = await request(STATS_SCALE_M, CONFIRM_MAX_PIXELS)

    sites_shares = coverage["sites"]["layers"]
    empty = [n for _, i, n in sites_layers if sites_shares.get(i) == 0]
    if empty:
        raise ValueError(cm.compute.error.no_sites_coverage.format(", ".join(empty)))

    shares = coverage["index"]["layers"]
    empty = [n for _, i, n in index_layers if shares.get(i) == 0]
    if empty:
        raise ValueError(cm.compute.error.no_coverage.format(", ".join(empty)))

    if coverage["index"].get("all") == 0:
        raise ValueError(cm.compute.error.no_common_coverage)

    sparse = [
        f"{name} ({round(100 * (1 - shares[layer_id]))}%)"
        for _, layer_id, name in index_layers
        if shares.get(layer_id) is not None and shares[layer_id] < SPARSE_COVERAGE
    ]
    if sparse:
        return cm.compute.warning.sparse_coverage.format(", ".join(sparse))
    return None


def get_image_stats(image, mask, geom):
    """Computes the summary areas of suitability image based on region and masked land in HA.

    Unscored cells are class 6 ("Unsuitable land") where the constraints
    remove them, and class 7 ("No data") where the constraints keep them but a
    benefit or cost layer has no data.

    Args:
        image (eeimage): restoration suitability values 1 to 5
        mask (eeimage): land kept by the constraints (masked elsewhere)
        geom (eegeomerty): an earth engine geometry

    Returns:
        eedictionary : a dictionary of suitability with the name of the region of intrest, list of values for each category, and total area.
    """
    image = image.unmask(ee.Image(6).where(mask.unmask(0).gt(0), 7))

    image = image.rename("image").round()

    composite = ee.Image.pixelArea().divide(10000).addBands(image)
    areas = _reduce_region_aoi(
        composite,
        geom,
        reducer=ee.Reducer.sum().group(1, "image"),
        scale=STATS_SCALE_M,
        maxPixels=1e12,
    ).get("groups")

    areas_list = ee.List(areas).map(lambda i: ee.Dictionary(i).get("sum"))
    total = areas_list.reduce(ee.Reducer.sum())

    out_dict = ee.Dictionary({"values": areas, "total": total})

    return out_dict


def get_image_percent_cover_pixelarea(
    image, aoi, name
) -> Dict[str, PercentageStatsDict]:
    """Get the percentage of masked area over the total."""
    # Be sure the mask is 0
    image = image.rename("image").unmask(0)

    composite = ee.Image.pixelArea().divide(10000).addBands(image)
    areas = _reduce_region_aoi(
        composite,
        aoi,
        reducer=ee.Reducer.sum().group(1, "image"),
        scale=STATS_SCALE_M,
        maxPixels=1e12,
    ).get("groups")
    areas = ee.List(areas)
    areas_list = areas.map(lambda i: ee.Dictionary(i).get("sum"))
    total = areas_list.reduce(ee.Reducer.sum())

    total_val = ee.Number(total)
    # get constraint area (e.g. groups class 0)
    # if the first group is 0 use it to calculate percent, else 0
    count_val = ee.Algorithms.If(
        ee.Algorithms.IsEqual(ee.Dictionary(areas.get(0)).get("image"), 0),
        areas_list.get(0),
        0,
    )

    percent = ee.Number(count_val).divide(total_val).multiply(100)

    value = ee.Dictionary({"values": {"percent": percent}, "total": [total_val]})

    return ee.Dictionary({name: value})


def get_image_mean(image, aoi, mask, name, main_aoi) -> Dict[str, MeanStatsDict]:
    """Computes the mean of image values not masked by constraints in relation to the total aoi.

    Returns dict name:{value:[],total:[]}.

    Args:
        image: The Earth Engine image to process
        aoi: Area of interest geometry
        mask: Mask to apply to the image
        name: Name for the output dictionary key
        main_aoi (bool): If the main aoi is being used, then the min and max values are also returned.

    Note: This function has been optimized to reduce the number of reduceRegion calls
    from 2 to 1 by reusing the masked mean calculation for the total value.
    """
    image = image.updateMask(mask)

    # Set the default values for the output
    result = ee.Dictionary(
        {
            "image_mean": 0,
            "image_max": 0,
            "image_min": 0,
        }
    )

    if main_aoi:
        image = image.rename(["image"])
        reducer = ee.Reducer.mean().combine(ee.Reducer.minMax(), sharedInputs=True)
    else:
        # if it is only one reducer, I have to rename the image.
        image = image.rename(["image_mean"])
        reducer = ee.Reducer.mean()

    # Single reduceRegion call instead of two
    result = result.combine(
        _reduce_region_aoi(
            image,
            aoi,
            reducer=reducer,
            scale=STATS_SCALE_M,
            maxPixels=1e13,
        )
    )

    from_ = ["image_mean", "image_max", "image_min"]
    to_ = ["mean", "max", "min"]

    values: MeanStatsValues = result.rename(from_, to_)

    value = ee.Dictionary({"total": [result.get("image_mean")], "values": values})

    return ee.Dictionary({name: value})


def get_image_sum(image, aoi, mask, name) -> Dict[str, SumStatsDict]:
    """Computes the sum of image values not masked by constraints in relation to the total aoi.

    returns dict name:{value:[],total:[]}.
    """
    area_ha = _reduce_region_aoi(
        ee.Image.pixelArea().divide(10000),
        aoi,
        reducer=ee.Reducer.sum(),
        scale=STATS_SCALE_M,
        maxPixels=1e13,
    ).get("area")

    sum_img = _reduce_region_aoi(
        image.reproject("EPSG:4326").updateMask(mask),
        aoi,
        reducer=ee.Reducer.sum(),
        scale=STATS_SCALE_M,
        maxPixels=1e13,
    )

    total_img = _reduce_region_aoi(
        image,
        aoi,
        reducer=ee.Reducer.sum(),
        scale=STATS_SCALE_M,
        maxPixels=1e13,
    )

    value = ee.Dictionary(
        {
            "total": [ee.Number(total_img.values().get(0)).divide(area_ha)],
            "values": {"sum": ee.Number(sum_img.values().get(0)).divide(area_ha)},
        }
    )

    return ee.Dictionary({name: value})
