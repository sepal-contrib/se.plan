"""All tools to build the suitability index."""

from typing import List, Literal, Optional, Tuple, Union

import ee

from component import model as cmod
from component import parameter as cp
from component.message import cm
from component.model.aoi_model import SeplanAoi
from component.scripts.aoi_geometry import _aoi_bbox
from component.scripts.validation import validate_mask_image_parameters


class Seplan:

    def __init__(
        self,
        aoi_model: SeplanAoi,
        benefit_model: cmod.BenefitModel,
        constraint_model: cmod.ConstraintModel,
        cost_model: cmod.CostModel,
    ):
        """A class to compute the different indices of seplan.

        We use a class instead of a comparaison to be able to compare multiple scenarios
        """
        # save the models as members
        self.aoi_model = aoi_model
        self.cost_model = cost_model
        self.benefit_model = benefit_model
        self.constraint_model = constraint_model

    def get_benefit_index(self, clip: bool = True) -> ee.Image:
        """Build the index exclusively on the benefits weighted approach."""
        aoi = self.aoi_model.feature_collection

        if not aoi:
            raise ValueError(cm.map.error.no_aoi)

        # Earth Engine returns 0 for x/0, so all-zero weights would give a map of
        # "Very low" everywhere instead of an error.
        if not any(w > 0 for w in self.benefit_model.weights):
            raise ValueError(cm.map.error.no_weight)

        # decompose benefit list to get only the image
        normalize_benefits = [
            quintiles(image, aoi) for image, _ in self.get_benefits_list()
        ]

        index = get_weighted_average(
            self.benefit_model.themes, normalize_benefits, self.benefit_model.weights
        )

        return index.clip(aoi) if clip is True else index

    def get_benefit_cost_index(self, clip: bool = True) -> ee.Image:
        """Build the benefit/cost ratio, or the benefits alone without a cost layer."""
        aoi = self.aoi_model.feature_collection
        benefit = self.get_benefit_index(clip=clip)
        index = benefit
        region = self.get_restoration_sites()

        # Without a cost layer every cell costs the same: the benefits rank the land.
        free = None
        if self.get_costs_list():
            cost = self.get_total_cost()
            # EE gives x/0 = 0, but a free site (or one where restoration pays)
            # has the best ratio: it stays out of the percentiles and takes the
            # top class, ranked inside it by its benefits.
            free = cost.lte(0)
            paid = cost.gt(0).selfMask()
            region = paid if region is None else paid.updateMask(region)
            index = index.divide(cost)

        index = _percentile(index, aoi, region_mask=region)
        if free is not None:
            # The benefit index is a weighted mean of classes 1-5, and 0.875
            # is where the dashboard's rounding starts class 5 (4.5 on 1-5).
            top_class = benefit.unitScale(1, 5).multiply(0.125).add(0.875)
            index = index.where(free, top_class)

        return index.clip(aoi) if clip is True else index

    def get_total_cost(self) -> ee.Image:
        """Sum of the cost layers ($/ha), without data where any cost layer has none."""
        total = ee.Image(0)
        for image, _ in self.get_costs_list():
            total = total.add(image)
        return total

    def get_constraint_index(self, clip: bool = True) -> ee.Image:
        """Get suitability index masked with constraints."""
        # Validate constraints before calculation
        is_valid, errors = self.constraint_model.validate_constraints_for_calculation()
        if not is_valid:
            error_msg = (
                "Cannot calculate constraint index due to invalid constraints. Please go to the questionnaire and fix the following issues:\n"
                + "\n".join(errors)
            )
            raise ValueError(error_msg)

        aoi = self.aoi_model.feature_collection
        mask_out_areas = reduce_constraints(self.get_masked_constraints_list())

        index = (
            self.get_benefit_cost_index(clip=clip)
            .multiply(4)
            .add(1)
            .updateMask(mask_out_areas)
        )

        return index.clip(aoi) if clip is True else index

    def get_suitability_map(self) -> ee.Image:
        """Final index for the map: removed land and land without data get their own value."""
        kept = reduce_constraints(self.get_masked_constraints_list())
        index = add_no_data_class(self.get_constraint_index(), kept)
        return index.clip(self.aoi_model.feature_collection)

    def get_restoration_sites(self) -> Optional[ee.Image]:
        """Mask of the potential restoration sites (cells kept by the mandatory constraints)."""
        model = self.constraint_model
        masks = [
            mask_image(model.assets[i], model.data_type[i], model.values[i])
            for i, layer_id in enumerate(model.ids)
            if layer_id in cp.mandatory_layers["constraint"]
        ]
        return reduce_constraints([[m, ""] for m in masks]) if masks else None

    def get_no_data_layers(self) -> List[Tuple[ee.Image, str, str]]:
        """Return (raw image, layer id, name) of every benefit, cost and optional constraint."""
        layers = []
        for model in (self.benefit_model, self.cost_model, self.constraint_model):
            for asset, layer_id, name in zip(model.assets, model.ids, model.names):
                if layer_id not in cp.mandatory_layers["constraint"]:
                    layers.append((ee.Image(asset), layer_id, name))
        return layers

    def get_index_layers(self) -> List[Tuple[ee.Image, str, str]]:
        """Return (raw image, layer id, name) of every benefit and cost."""
        return [
            (ee.Image(asset), layer_id, name)
            for model in (self.benefit_model, self.cost_model)
            for asset, layer_id, name in zip(model.assets, model.ids, model.names)
        ]

    def get_sites_layers(self) -> List[Tuple[ee.Image, str, str]]:
        """Return (raw image, layer id, name) of the mandatory constraints that set the sites."""
        model = self.constraint_model
        return [
            (ee.Image(asset), layer_id, name)
            for asset, layer_id, name in zip(model.assets, model.ids, model.names)
            if layer_id in cp.mandatory_layers["constraint"]
        ]

    def get_benefits_list(self) -> List[Tuple[ee.Image, str]]:
        """Returns a list of named ee_image benefits from user input."""
        return [
            [ee.Image(asset), self.benefit_model.ids[i]]
            for i, asset in enumerate(self.benefit_model.assets)
        ]

    def get_costs_list(self) -> List[Tuple[ee.Image, str]]:
        """Returns a list of named costs ee.Images from user input."""
        return [
            [ee.Image(asset), self.cost_model.ids[i]]
            for i, asset in enumerate(self.cost_model.assets)
        ]

    def get_masked_constraints_list(self) -> List[Tuple[ee.Image, str]]:
        """Returns a list of named constraints masks from user input."""
        # create the mask from the constraints
        masked_data = []
        for i, asset in enumerate(self.constraint_model.assets):
            # differentiate between different data types.

            data_type = self.constraint_model.data_type[i]
            values = self.constraint_model.values[i]
            layer_id = self.constraint_model.ids[i]
            layer_name = self.constraint_model.names[i]

            try:
                masked_image = mask_image(asset, data_type, values)
                # set the name of the image as a property of the image
                masked_data.append([masked_image.rename("mask"), layer_id])
            except Exception as e:
                # Provide context about which constraint failed
                raise Exception(
                    f"Error processing constraint '{layer_name}' ({layer_id}): {str(e)}"
                ) from e

        return masked_data


def asset_to_image(asset_id: str) -> ee.Image:
    """Convert an asset to an image."""
    return ee.Image(asset_id).select(0).selfMask()


def mask_image(
    asset_id: str,
    data_type: Literal["binary", "categorical", "continuous"],
    maskout_values: list,
) -> ee.Image:
    """Mask out an image based on its data type and input values."""
    # Validate parameters using centralized validation
    validate_mask_image_parameters(asset_id, data_type, maskout_values)

    # Read no-data as 0, also outside the layer's footprint: a layer smaller
    # than the AOI must not remove the land it does not cover.
    image = ee.Image(asset_id).select(0).unmask(0, False)

    if data_type == "binary":
        # mask out image values that are equal to user's input
        return image.eq(maskout_values[0]).Not().selfMask()

    elif data_type == "categorical":
        to_mask_values = ee.List(maskout_values)
        mask_value = ee.List.repeat(0, to_mask_values.size())
        return image.remap(to_mask_values, mask_value, 1).selfMask()

    elif data_type == "continuous":
        min_, max_ = maskout_values
        return image.gt(min_).And(image.lt(max_)).Not().selfMask()


def reduce_constraints(masked_constraints_list: List[Tuple[ee.Image, str]]) -> ee.Image:
    """Reduce constraints list and returns one image masked."""
    constraints = [constraint for constraint, _ in masked_constraints_list]
    return ee.Image(constraints).mask().reduce(ee.Reducer.min()).gt(0).selfMask()


def add_no_data_class(index: ee.Image, kept: ee.Image) -> ee.Image:
    """Fill the masked index: 0 where constraints remove land, ``cp.MAP_NO_DATA_VALUE`` where they keep it unscored."""
    background = ee.Image(0).where(kept.unmask(0).gt(0), cp.MAP_NO_DATA_VALUE)
    return index.unmask(background)


def _percentile(
    ee_image: ee.Image,
    aoi: ee.FeatureCollection,
    scale: int = 1000,
    percentile: Tuple[int, int] = [3, 97],
    region_mask: Optional[ee.Image] = None,
) -> ee.Image:
    """Return a normalized version of the layer image.

    The percentiles come from the AOI cells inside ``region_mask`` (all AOI
    cells if None or if the mask keeps no AOI cell), on a grid of ``scale``
    meters: the method's grid cell is 30 arc-seconds (~1 km).
    """
    ee_image = ee_image.select(0)
    clipped = ee_image.rename("img").clip(aoi)

    def get_percents(image: ee.Image) -> ee.Dictionary:
        return image.reduceRegion(
            reducer=ee.Reducer.percentile(percentiles=percentile),
            geometry=_aoi_bbox(aoi),
            scale=scale,
            maxPixels=1e13,
        )

    low_key, high_key = (f"img_p{p}" for p in percentile)
    percents = get_percents(clipped)
    if region_mask is not None:
        in_region = get_percents(clipped.updateMask(region_mask))
        # IsEqual, not the value itself: If() reads a percentile of 0 as false
        no_cells = ee.Algorithms.IsEqual(in_region.get(low_key), None)
        percents = ee.Dictionary(ee.Algorithms.If(no_cells, percents, in_region))

    # No value on the AOI's grid, e.g. when the benefit and cost layers have
    # data on different sites only: any scale will do, as the image is masked.
    no_value = ee.Algorithms.IsEqual(percents.get(low_key), None)
    low = ee.Number(ee.Algorithms.If(no_value, 0, percents.get(low_key)))
    high = ee.Number(ee.Algorithms.If(no_value, 1, percents.get(high_key)))
    high = high.add(0.1e-13)

    return ee_image.unitScale(low, high).clamp(0, 1).float()


def _min_max(
    ee_image: ee.Image,
    aoi: ee.FeatureCollection,
    scale: int = 10000,
) -> ee.Image:
    """Return a normalized version of the layer image."""
    ee_image = ee_image.select(0)
    clipped = ee_image.rename("img").clip(aoi)
    min_max = clipped.reduceRegion(
        reducer=ee.Reducer.minMax(),
        geometry=_aoi_bbox(aoi),
        scale=scale,
        maxPixels=1e13,
    )
    low = ee.Number(min_max.get("img_min"))
    high = ee.Number(min_max.get("img_max")).add(0.1e-13)

    return ee_image.unitScale(low, high).float()


def get_weighted_average(
    themes: List[str], images: List[ee.Image], weights: List[float]
) -> ee.Image:
    """Creates a weighted average of images based on a list of weights.

    Note that images and weights must be in the same order.
    """
    # Create an empty dictionary with the themes as keys
    default = {"image": ee.Image(0), "weight": 0, "nb": 0}
    theme_images = {k: default.copy() for k in set(themes)}

    for idx, image in enumerate(images):
        #  Get the theme of the image by the index of the asset
        theme_image = theme_images[themes[idx]]
        theme_image["image"] = theme_image["image"].add(image)
        theme_image["weight"] += weights[idx]
        theme_image["nb"] += 1

    for v in theme_images.values():
        # For those themes with multiple images, we get the simple average
        # in both the image and the weight
        v["image"] = v["image"].divide(v["nb"])
        v["weight"] = round(v["weight"] / v["nb"], 5)

    total_weight = sum([v["weight"] for v in theme_images.values()])

    weighted_image = ee.Image(0)
    for v in theme_images.values():
        # Get the weighted image by multiplying the image by the weight
        weighted_theme = v["image"].multiply(ee.Image(v["weight"]).divide(total_weight))

        # Add the weighted image
        weighted_image = weighted_image.add(weighted_theme)

    return weighted_image


def quintiles(
    ee_image: ee.Image, ee_aoi: Union[ee.FeatureCollection, ee.Geometry]
) -> ee.Image:
    """Return a normalized quintile image of the input image over the aoi."""
    # ee_image.projection().nominalScale().multiply(2)

    band_name = ee.String(ee_image.bandNames().get(0))
    clipped = ee_image.clip(ee_aoi)
    quintiles_dict = clipped.reduceRegion(
        reducer=ee.Reducer.percentile(percentiles=[20, 40, 60, 80]),
        geometry=_aoi_bbox(ee_aoi),
        tileScale=2,
        scale=100,
        maxPixels=1e13,
    )

    quintiles_names = ee.List(["p20", "p40", "p60", "p80"]).map(
        lambda quintile_name: band_name.cat("_").cat(ee.String(quintile_name))
    )

    # Without data in the AOI the percentiles are null, and a null threshold
    # fails: any threshold will do, as the classes stay masked.
    no_data = ee.Algorithms.IsEqual(quintiles_dict.get(quintiles_names.get(0)), None)
    quintiles_dict = ee.Dictionary(
        ee.Algorithms.If(
            no_data,
            ee.Dictionary.fromLists(quintiles_names, [0, 0, 0, 0]),
            quintiles_dict,
        )
    )

    low = ee.Number(quintiles_dict.get(quintiles_names.get(0)))
    lowmed = ee.Number(quintiles_dict.get(quintiles_names.get(1)))
    highmed = ee.Number(quintiles_dict.get(quintiles_names.get(2)))
    high = ee.Number(quintiles_dict.get(quintiles_names.get(3)))

    # A value of 0 is a real lowest benefit (e.g. no carbon to gain), so only
    # cells without data stay empty.
    return (
        ee.Image(0)
        .where(ee_image.lte(low), 1)
        .where(ee_image.gt(low).And(ee_image.lte(lowmed)), 2)
        .where(ee_image.gt(lowmed).And(ee_image.lte(highmed)), 3)
        .where(ee_image.gt(highmed).And(ee_image.lte(high)), 4)
        .where(ee_image.gt(high), 5)
    ).updateMask(ee_image.mask().gt(0))
