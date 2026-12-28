"""Verify exported IFC anchor origins against independent map coordinates."""

import argparse
from collections import defaultdict
import csv
from decimal import Decimal, InvalidOperation, localcontext
import hashlib
import io
import json
import os
from pathlib import Path
import re
import sys
import tempfile

from ifc_model import (
    MAX_MAGNITUDE,
    ProfileError,
    SUPPORTED_CRS,
    map_conversion,
    marker_position,
    read_model,
)


FIELDS = ["global_id", "easting_m", "northing_m"]
IFC_ID = re.compile(r"[0-3][0-9A-Za-z_$]{21}")
NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")
MAX_IFC_BYTES = 64 * 1024 * 1024
MAX_CSV_BYTES = 2 * 1024 * 1024
MAX_CONTROLS = 10_000
MIN_SPREAD = Decimal("0.001")
EXIT_CODES = {"pass": 0, "outside_tolerance": 1, "not_assessed": 2}


def snapshot(path, extension, limit):
    if path.suffix.lower() != extension or not path.is_file():
        raise ValueError(f"Expected an existing {extension} file: {path}")
    with path.open("rb") as source:
        size = os.fstat(source.fileno()).st_size
        if not 0 < size <= limit:
            raise ValueError(f"{extension} input must contain 1 to {limit} bytes.")
        data = source.read(limit + 1)
        if len(data) != size or os.fstat(source.fileno()).st_size != size:
            raise ValueError(f"{extension} input size changed while reading.")
    return data


def number(text, label):
    text = text.strip()
    if len(text) > 64 or not NUMBER.fullmatch(text):
        raise ValueError(f"{label} must be a finite decimal number.")
    try:
        value = Decimal(text)
    except InvalidOperation as error:
        raise ValueError(f"{label} must be a finite decimal number.") from error
    if value and (value.adjusted() < -20 or abs(value) > MAX_MAGNITUDE):
        raise ValueError(f"{label} is outside the supported numeric range.")
    return value if value else Decimal(0)


def has_spread(points):
    first_e, first_n = points[0]
    offsets = [(e - first_e, n - first_n) for e, n in points[1:]]
    line_e, line_n = max(offsets, key=lambda point: point[0] ** 2 + point[1] ** 2)
    line_squared = line_e ** 2 + line_n ** 2
    return line_squared >= MIN_SPREAD ** 2 and any(
        (line_e * n - line_n * e) ** 2 >= MIN_SPREAD ** 2 * line_squared
        for e, n in offsets
    )


def controls_from_csv(data):
    text = data.decode("utf-8-sig")
    if "\x00" in text:
        raise ValueError("CSV contains a NUL character.")
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    if next(reader, None) != FIELDS:
        raise ValueError(f"CSV header must be {','.join(FIELDS)}.")
    controls = {}
    points = set()
    for row in reader:
        if len(controls) == MAX_CONTROLS:
            raise ValueError(f"CSV can contain at most {MAX_CONTROLS} controls.")
        line = reader.line_num
        if len(row) != len(FIELDS) or not IFC_ID.fullmatch(row[0]):
            raise ValueError(f"CSV line {line} requires a valid IFC GlobalId and two coordinates.")
        global_id, east, north = row
        if global_id in controls:
            raise ValueError(f"CSV line {line} duplicates GlobalId {global_id}.")
        point = (number(east, f"CSV line {line} easting"), number(north, f"CSV line {line} northing"))
        if point in points:
            raise ValueError(f"CSV line {line} duplicates a control position.")
        controls[global_id] = point
        points.add(point)
    if len(controls) < 3 or not has_spread(list(controls.values())):
        raise ValueError("CSV requires at least three non-collinear control positions with 0.001 m spread.")
    return controls


def coordinates(easting, northing):
    return {"easting_m": float(easting), "northing_m": float(northing)}


def report_row(global_id, expected, status="not_assessed", reason=None):
    return {
        "global_id": global_id,
        "status": status,
        "reason": reason,
        "expected": coordinates(*expected),
        "observed": None,
        "delta": None,
        "residual_m": None,
        "local": None,
    }


def assess_marker(global_id, expected, matches, conversion, tolerance):
    if not matches:
        return report_row(global_id, expected, "missing", "marker_global_id_not_found")
    if len(matches) != 1:
        return report_row(global_id, expected, "unsupported", "duplicate_marker_global_id")
    marker = matches[0]
    try:
        x, y = marker_position(marker, conversion.context)
    except ProfileError as error:
        return report_row(global_id, expected, "unsupported", str(error))
    easting, northing = conversion.project(x, y)
    delta_e = easting - expected[0]
    delta_n = northing - expected[1]
    residual_squared = delta_e ** 2 + delta_n ** 2
    outside = residual_squared > tolerance ** 2
    row = report_row(
        global_id, expected, "outside_tolerance" if outside else "pass",
        "horizontal_residual_exceeds_tolerance" if outside else None,
    )
    row.update(
        observed=coordinates(easting, northing),
        delta=coordinates(delta_e, delta_n),
        residual_m=float(residual_squared.sqrt()),
        local={"x_m": float(x), "y_m": float(y)},
    )
    return row


def verify(model, controls, crs, tolerance, fingerprints):
    conversion_id = None
    try:
        conversion = map_conversion(model, crs)
    except ProfileError as error:
        status, reason = "not_assessed", str(error)
        anchors = [report_row(key, expected, reason=reason) for key, expected in controls.items()]
    else:
        conversion_id = conversion.step_id
        markers = defaultdict(list)
        for entity in model.by_type("IfcRoot"):
            if entity.GlobalId in controls:
                markers[entity.GlobalId].append(entity)
        anchors = [
            assess_marker(key, expected, markers[key], conversion, tolerance)
            for key, expected in controls.items()
        ]
        outcomes = {row["status"] for row in anchors}
        if outcomes & {"missing", "unsupported"}:
            status, reason = "not_assessed", "incomplete_anchor_assessment"
        elif "outside_tolerance" in outcomes:
            status, reason = "outside_tolerance", "one_or_more_horizontal_residuals_exceed_tolerance"
        else:
            status, reason = "pass", None
    return {
        "receipt_version": 1,
        "status": status,
        "reason": reason,
        "ifc_schema": model.schema_identifier,
        "crs": crs,
        "tolerance_m": float(tolerance),
        "map_conversion_step_id": conversion_id,
        "input_sha256": fingerprints,
        "anchors": anchors,
    }


def write_receipt(path, receipt):
    if path.suffix.lower() != ".json":
        raise ValueError("Receipt path must end in .json.")
    if path.exists() or path.is_symlink():
        raise ValueError(f"Receipt already exists. Select a new path: {path}")
    staged = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".ifc-anchor-", delete=False) as output:
            staged = Path(output.name)
            output.write(receipt.encode("ascii"))
        if os.name == "nt":
            staged.rename(path)
        else:
            # On POSIX, rename can replace a file that appears after the existence check.
            os.link(staged, path)
    finally:
        if staged is not None:
            staged.unlink(missing_ok=True)


def run(args):
    if args.crs != SUPPORTED_CRS:
        raise ValueError(f"This profile requires --crs {SUPPORTED_CRS}.")
    tolerance = number(args.tolerance_m, "Tolerance")
    if tolerance <= 0:
        raise ValueError("Tolerance must be greater than zero.")
    if not args.dry_run and args.out is None:
        raise ValueError("Specify --out for a saved receipt, or use --dry-run.")

    csv_bytes = snapshot(args.controls, ".csv", MAX_CSV_BYTES)
    with localcontext() as context:
        context.prec = 50
        controls = controls_from_csv(csv_bytes)
        ifc_bytes = snapshot(args.model, ".ifc", MAX_IFC_BYTES)
        model = read_model(ifc_bytes)
        result = verify(model, controls, args.crs, tolerance, {
            "ifc": hashlib.sha256(ifc_bytes).hexdigest(),
            "controls": hashlib.sha256(csv_bytes).hexdigest(),
        })
    receipt = json.dumps(result, indent=2, allow_nan=False) + "\n"
    status = result["status"]
    if args.dry_run:
        sys.stdout.buffer.write(receipt.encode("ascii"))
    else:
        write_receipt(args.out, receipt)
        print(f"{status} | {len(controls)} controls | {args.out}")
    return EXIT_CODES[status]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    command = commands.add_parser("verify", help="check IFC anchors and produce a JSON receipt")
    command.add_argument("model", type=Path, help="IFC4 STEP export")
    command.add_argument("--controls", required=True, type=Path, help="independent approved CSV")
    command.add_argument("--crs", required=True, help=f"approved map CRS ({SUPPORTED_CRS})")
    command.add_argument("--tolerance-m", required=True, help="positive horizontal tolerance in metres")
    command.add_argument("--out", type=Path, help="new JSON receipt path")
    command.add_argument("--dry-run", action="store_true", help="send the receipt to stdout without writing a file")
    args = parser.parse_args()
    try:
        return run(args)
    except UnicodeDecodeError:
        print("Input error: IFC and control CSV files must use UTF-8 or ASCII.", file=sys.stderr)
    except (ValueError, OSError, csv.Error, RuntimeError) as error:
        print(f"Input or output error: {error}", file=sys.stderr)
    return 3


if __name__ == "__main__":
    sys.exit(main())
