# 1. Name

IFC Anchor Check

# 2. Description

IFC Anchor Check is a local command-line research kit for building information modelling (BIM) and geographic information system (GIS) coordinators. It compares marker origins in an exported Industry Foundation Classes (IFC) file with separately approved map coordinates. It records the result for each marker in a JSON receipt. This version supports Windows x64 with Python 3.11.

# 3. Sample Situation Problem

A coordinator receives a building model for a map handoff. The export declares the expected coordinate reference system, but its placement can be incorrect. The coordinator has the IFC4 export and a separate table of approved locations for three marker IDs.

1. Put the export and control table in the local `Samples` folder.
2. Run the check with the approved coordinate reference system and tolerance.
3. Read the receipt in `Results`.

In the synthetic scenario, all three controls pass in the clean export. A 0.20 m easting shift puts all three controls outside the sample tolerance of 0.05 m. A model with no map conversion gives `not_assessed`.

# 4. Download, Install and Run

1. Install 64-bit Python 3.11 with the Windows `py` launcher if needed. See the [Python Windows guide](https://docs.python.org/3.11/using/windows.html).
2. Open PowerShell.
3. Get the project from GitHub. If you have Git, run `git clone https://github.com/ChrizBoticario/IFC_Anchor_Check.git`. You can also select **Code → Download ZIP** on GitHub and extract the download.
4. Set the working directory to the folder that contains this README. The command below assumes you cloned it from your current directory. If you extracted a ZIP, use the extracted folder name.

   ```powershell
   Set-Location -LiteralPath .\IFC_Anchor_Check
   ```

5. Create the local environment if `.venv` is absent.

   ```powershell
   py -3.11 -m venv .venv
   ```

6. Install the pinned packages on a new checkout. Internet access is needed for this step.

   ```powershell
   .\.venv\Scripts\python.exe -m pip install --no-cache-dir --only-binary=:all: -r requirements.txt
   ```

7. Create the private input and output folders.

   ```powershell
   New-Item -ItemType Directory -Force -Path .\Samples, .\Results | Out-Null
   ```

8. Copy your IFC4 export to `Samples/handoff.ifc`.
9. Save the independently approved table as `Samples/approved-controls.csv`. The header is `global_id,easting_m,northing_m`. Each row contains one exact IFC marker ID and its approved easting and northing in metres.
10. Run the check from the same working directory. The tolerance in the command is an example. Use your approved tolerance in metres.

   ```powershell
   .\.venv\Scripts\python.exe .\Codes\ifc_anchor_check.py verify .\Samples\handoff.ifc --controls .\Samples\approved-controls.csv --crs EPSG:32651 --tolerance-m 0.05 --out .\Results\first-handoff.json
   ```

11. Read the status in the terminal.
12. Open the receipt to see each expected coordinate, observed coordinate, horizontal residual and reason.

   | Exit | Status | Meaning |
   | --- | --- | --- |
   | 0 | `pass` | Every supplied marker is within the tolerance. |
   | 1 | `outside_tolerance` | Every supplied marker could be checked. One or more exceed the tolerance. |
   | 2 | `not_assessed` | The model or one or more markers could not be checked. Read the receipt for the reason. A command syntax error also returns 2 and prints usage. |
   | 3 | Error | Read the diagnostic. Correct the input, tolerance or receipt path. |

13. To run again, use a new receipt filename.

Press Ctrl+C to stop a running check.

If a receipt cannot be saved, confirm that its parent folder exists and the filename is unused. To preview a full receipt without saving it, use `--dry-run` and omit `--out`. Check the same exit code.

## Supported inputs

- Use an uncompressed IFC4 STEP file up to 64 MiB. Use ASCII or UTF-8 text.
- Use one declared 3D Model context with the world axes at their default origin and orientation. Use one ordinary `IfcMapConversion` and declare metres for the project length unit and map unit. The projected reference system name must be `EPSG:32651`. The `--crs` value must match it.
- Use `IfcBuildingElementProxy` markers with 3D `IfcLocalPlacement`. A placement chain can contain up to 64 links. Use default or orthogonal placement axes. A marker with geometry must use the declared Model context or its subcontext. The check uses the marker placement origin.
- Use a UTF-8 CSV up to 2 MiB, with 3 to 10,000 distinct IDs and control positions. Start from the first point and its farthest point. A third point must be at least 0.001 m from their line. The first two points must be at least 0.001 m apart.
- The tolerance is inclusive. The result applies to the horizontal marker origins. IFC geometry, vertical position and survey accuracy are outside the assessment.

## Optional demo

Generate fictional inputs in a new directory. Then run the same launcher.

```powershell
.\.venv\Scripts\python.exe .\Codes\make_demo.py .\Samples\demo
.\.venv\Scripts\python.exe .\Codes\ifc_anchor_check.py verify .\Samples\demo\shifted.ifc --controls .\Samples\demo\controls.csv --crs EPSG:32651 --tolerance-m 0.05 --dry-run
```

Expect exit 1 and three residuals of 0.20 m. Substitute `clean.ifc` for a pass, `moved.ifc` for one shifted marker, or `missing-transform.ifc` for an incomplete assessment. Remove the generated demo inputs after the check.

See the [scope and acceptance checks](Documentation/Scope.md) and [dependency notice](Documentation/Dependencies.md).
