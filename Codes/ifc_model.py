"""Read the project's bounded IFC4 map and marker placement profile."""

from dataclasses import dataclass
from decimal import Decimal
from math import hypot, isfinite
from typing import Any

import ifcopenshell
from ifcopenshell.util.placement import get_axis2placement


SUPPORTED_CRS = "EPSG:32651"
MAX_MAGNITUDE = 10**12
MAX_PLACEMENT_DEPTH = 64


class ProfileError(ValueError):
    """The model or marker cannot be assessed using the supported profile."""


@dataclass(frozen=True)
class MapConversion:
    step_id: int
    context: Any
    easting: Decimal
    northing: Decimal
    x_axis: tuple[Decimal, Decimal]
    scale: Decimal

    def project(self, x: Decimal, y: Decimal) -> tuple[Decimal, Decimal]:
        cosine, sine = self.x_axis
        return (
            self.easting + self.scale * (cosine * x - sine * y),
            self.northing + self.scale * (sine * x + cosine * y),
        )


def read_model(data: bytes) -> ifcopenshell.file:
    text = data.decode("utf-8-sig").strip()
    if not text.startswith("ISO-10303-21;") or not text.endswith("END-ISO-10303-21;"):
        raise ValueError("IFC input must be a complete STEP file.")

    ifcopenshell.get_log()
    try:
        model = ifcopenshell.file.from_string(text)
    except (RuntimeError, ValueError) as error:
        raise ValueError("IfcOpenShell could not parse the IFC STEP file.") from error
    if "error" in ifcopenshell.get_log().casefold():
        raise ValueError("IfcOpenShell reported a STEP parse error.")
    return model


def is_metre(unit: Any) -> bool:
    return (
        unit is not None
        and unit.is_a() == "IfcSIUnit"
        and unit.UnitType == "LENGTHUNIT"
        and unit.Name == "METRE"
        and unit.Prefix is None
    )


def scalar(value: Any, reason: str) -> Decimal:
    if not isinstance(value, (int, float)) or not isfinite(value) or abs(value) > MAX_MAGNITUDE:
        raise ProfileError(reason)
    return Decimal(str(value))


def direction(ratio: Any, default: tuple[float, ...]) -> tuple[float, ...]:
    if ratio is None:
        return default
    values = ratio.DirectionRatios
    if (
        len(values) != 3
        or not all(isfinite(value) and abs(value) <= MAX_MAGNITUDE for value in values)
        or hypot(*values) < 1e-12
    ):
        raise ProfileError("invalid_axis_direction")
    size = hypot(*values)
    return tuple(value / size for value in values)


def axis_facts(placement: Any) -> tuple[tuple, tuple, tuple]:
    if placement is None or placement.is_a() != "IfcAxis2Placement3D":
        raise ProfileError("unsupported_axis_placement")
    if placement.Location is None:
        raise ProfileError("missing_axis_location")
    coordinates = placement.Location.Coordinates
    if len(coordinates) != 3:
        raise ProfileError("unsupported_axis_location")
    for coordinate in coordinates:
        scalar(coordinate, "invalid_axis_coordinate")
    if (placement.Axis is None) != (placement.RefDirection is None):
        raise ProfileError("incomplete_axis_directions")
    z_axis = direction(placement.Axis, (0.0, 0.0, 1.0))
    x_axis = direction(placement.RefDirection, (1.0, 0.0, 0.0))
    if abs(sum(x * z for x, z in zip(x_axis, z_axis))) > 1e-12:
        raise ProfileError("unsupported_nonorthogonal_axes")
    return coordinates, x_axis, z_axis


def map_conversion(model: ifcopenshell.file, expected_crs: str) -> MapConversion:
    if model.schema_identifier != "IFC4":
        raise ProfileError("unsupported_ifc_schema")
    projects = model.by_type("IfcProject")
    if len(projects) != 1:
        raise ProfileError("expected_one_ifc_project")
    project = projects[0]
    assignment = project.UnitsInContext
    declared_units = assignment.Units if assignment is not None else ()
    units = [unit for unit in declared_units if getattr(unit, "UnitType", None) == "LENGTHUNIT"]
    if len(units) != 1 or not is_metre(units[0]):
        raise ProfileError("unsupported_project_length_unit")

    model_contexts = [
        context for context in model.by_type("IfcGeometricRepresentationContext", include_subtypes=False)
        if context.CoordinateSpaceDimension == 3
    ]
    if len(model_contexts) != 1:
        raise ProfileError("expected_one_3d_model_context")
    context = model_contexts[0]
    if context not in (project.RepresentationContexts or ()) or context.ContextType != "Model":
        raise ProfileError("unsupported_project_model_context")
    location, x_axis, z_axis = axis_facts(context.WorldCoordinateSystem)
    if location != (0, 0, 0) or x_axis != (1, 0, 0) or z_axis != (0, 0, 1):
        raise ProfileError("nonidentity_world_coordinate_system")

    operations = model.by_type("IfcCoordinateOperation")
    if not operations:
        raise ProfileError("missing_map_conversion")
    if len(operations) != 1 or operations[0].is_a() != "IfcMapConversion":
        raise ProfileError("expected_one_ordinary_map_conversion")
    conversion = operations[0]
    if conversion.SourceCRS != context:
        raise ProfileError("map_conversion_context_mismatch")
    target = conversion.TargetCRS
    if target is None or target.is_a() != "IfcProjectedCRS":
        raise ProfileError("unsupported_target_crs")
    if target.Name != expected_crs:
        raise ProfileError("declared_crs_mismatch")
    if not is_metre(target.MapUnit):
        raise ProfileError("unsupported_map_length_unit")

    easting = scalar(conversion.Eastings, "invalid_map_easting")
    northing = scalar(conversion.Northings, "invalid_map_northing")
    scalar(conversion.OrthogonalHeight, "invalid_map_height")
    a, b = conversion.XAxisAbscissa, conversion.XAxisOrdinate
    if a is None and b is None:
        a, b = 1, 0
    a = scalar(a, "invalid_map_x_axis")
    b = scalar(b, "invalid_map_x_axis")
    axis_length = (a * a + b * b).sqrt()
    if not axis_length:
        raise ProfileError("invalid_map_x_axis")
    scale = Decimal(1) if conversion.Scale is None else scalar(conversion.Scale, "invalid_map_scale")
    if scale <= 0:
        raise ProfileError("invalid_map_scale")
    return MapConversion(conversion.id(), context, easting, northing, (a / axis_length, b / axis_length), scale)


def marker_position(marker: Any, context: Any) -> tuple[Decimal, Decimal]:
    if marker.is_a() != "IfcBuildingElementProxy":
        raise ProfileError("unsupported_marker_type")
    if marker.Representation is not None:
        for representation in marker.Representation.Representations:
            used_context = representation.ContextOfItems
            if used_context and used_context.is_a() == "IfcGeometricRepresentationSubContext":
                used_context = used_context.ParentContext
            if used_context != context:
                raise ProfileError("marker_context_mismatch")

    placement = marker.ObjectPlacement
    if placement is None:
        raise ProfileError("missing_marker_placement")
    matrices = []
    seen = set()
    while placement is not None:
        if placement.is_a() != "IfcLocalPlacement":
            raise ProfileError("unsupported_marker_placement")
        if placement.id() in seen:
            raise ProfileError("cyclic_marker_placement")
        if len(matrices) == MAX_PLACEMENT_DEPTH:
            raise ProfileError("marker_placement_depth_exceeded")
        seen.add(placement.id())
        axis_facts(placement.RelativePlacement)
        matrices.append(get_axis2placement(placement.RelativePlacement))
        placement = placement.PlacementRelTo
    matrix = matrices.pop()
    for child in reversed(matrices):
        matrix = matrix @ child
    return (
        scalar(float(matrix[0, 3]), "invalid_resolved_marker_coordinate"),
        scalar(float(matrix[1, 3]), "invalid_resolved_marker_coordinate"),
    )
