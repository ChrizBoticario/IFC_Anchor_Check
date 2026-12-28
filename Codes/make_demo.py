"""Generate fictional, self-contained IFC4 examples and a fixed control table."""

import argparse
from pathlib import Path

import ifcopenshell


CONTROLS = """global_id,easting_m,northing_m
0000000000000000000001,500000,1600000
0000000000000000000002,500012,1600003
0000000000000000000003,500004,1600018
"""


def example(easting, move_marker):
    model = ifcopenshell.file(schema="IFC4")

    def axis_at(x, y):
        point = model.create_entity("IfcCartesianPoint", Coordinates=(x, y, 0.0))
        return model.create_entity("IfcAxis2Placement3D", Location=point)

    metre = model.create_entity("IfcSIUnit", UnitType="LENGTHUNIT", Name="METRE")
    units = model.create_entity("IfcUnitAssignment", Units=[metre])
    context = model.create_entity(
        "IfcGeometricRepresentationContext",
        ContextType="Model",
        CoordinateSpaceDimension=3,
        Precision=0.00001,
        WorldCoordinateSystem=axis_at(0.0, 0.0),
    )
    model.create_entity(
        "IfcProject",
        GlobalId="0000000000000000000000",
        Name="Fictional coordination handoff",
        RepresentationContexts=[context],
        UnitsInContext=units,
    )
    if easting is not None:
        crs = model.create_entity("IfcProjectedCRS", Name="EPSG:32651", MapUnit=metre)
        model.create_entity(
            "IfcMapConversion",
            SourceCRS=context,
            TargetCRS=crs,
            Eastings=easting,
            Northings=1600000.0,
            OrthogonalHeight=0.0,
        )
    frame = model.create_entity("IfcLocalPlacement", RelativePlacement=axis_at(4.0, 3.0))
    for index, (x, y) in enumerate(((0.0, 0.0), (12.0, 3.0), (0.0, 15.0)), 1):
        placement = model.create_entity(
            "IfcLocalPlacement",
            PlacementRelTo=frame if index == 3 else None,
            RelativePlacement=axis_at(x + (0.20 if move_marker and index == 3 else 0), y),
        )
        model.create_entity(
            "IfcBuildingElementProxy",
            GlobalId=f"{index:022d}",
            Name=f"Fictional anchor {index}",
            ObjectPlacement=placement,
            PredefinedType="USERDEFINED",
            ObjectType="Control marker",
        )
    return model


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="new directory for the synthetic inputs")
    args = parser.parse_args()
    try:
        args.directory.mkdir(parents=True, exist_ok=False)
        (args.directory / "controls.csv").write_text(CONTROLS, encoding="utf-8", newline="")
        for name, east, moved in (
            ("clean", 500000.0, False),
            ("shifted", 500000.20, False),
            ("moved", 500000.0, True),
            ("missing-transform", None, False),
        ):
            example(east, moved).write(str(args.directory / f"{name}.ifc"))
    except OSError as error:
        parser.exit(3, f"Demo error: {error}\n")


if __name__ == "__main__":
    main()
