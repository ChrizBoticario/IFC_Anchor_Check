# Research kit scope

MAJ-20261211-05-W-C05 · acceptance contract 0.1

A building information modelling (BIM) or geographic information system (GIS) coordinator receives an Industry Foundation Classes (IFC) export and a separate approved control table. The coordinator uses a local Windows x64 command to compare the declared map placement of three or more explicit markers with their approved horizontal map coordinates. The coordinator receives a JSON receipt with the result for each marker and a process exit code for the whole check.

## Design and stages

1. Research compares IFC-Lite and a short IfcOpenShell control calculation. The result informs qualification for a standalone product. The owner selected this project for local work.
2. Main Codex scopes and implements an offline Python 3.11 x64 command with a pinned IfcOpenShell wheel. Python can use the parser and placement library in the same process. A second runtime and parser bridge would increase installation effort for this slice.
3. Quality supplies independently authored inputs and runs the documented command against the integrated source. Record input and source fingerprints and the expected and observed results.
4. Creative produces a labelled illustration. A separate review confirms the saved image and dimensions.
5. Release returns the canonical tree, working environment, evidence and owner acceptance decision in this chat.

The normal entry point is `.venv\Scripts\python.exe Codes\ifc_anchor_check.py verify` from the root. Setup needs a Python 3.11 x64 installation and the Windows wheel and dependencies listed in the root requirements file. Routine runs need no connection. `Codes/` contains source, `Assets/` is available for runtime assets and `Documentation/` contains instructions. Keep `Tests/`, `Results/`, `Samples/` and `Portfolio/` local. Delete generated sample IFC and CSV files after the checks. Keep scripts and derived evidence.

The local experiment uses original synthetic inputs, free public references and an already available Windows PC. Use one task cycle and allow focused repairs with fresh checks. Paid access, real project inputs, field checks, a public launch and standalone Major promotion require separate evidence or authority.

## Profile

Accept IFC4 STEP with one declared 3D Model context and an identity world coordinate system. Require one ordinary map conversion, explicit metre project and map units, and a projected coordinate reference system identified as EPSG:32651. Compare named `IfcBuildingElementProxy` entities by exact compressed GlobalId. Resolve their 3D local placements through a chain in that context. Accept a representation-free marker with explicit placement. A supplied representation must be in the same Model context or one of its subcontexts. Require distinct control locations with spread of at least 0.001 m in two dimensions.

The evaluation uses horizontal easting and northing. It excludes elevation assessment, coordinate reprojection, model repair, fitting, geometry checks and field accuracy assurance. Sample acceptance uses 0.05 m as a synthetic test setting. Obtain a separate approved tolerance and control table for an actual handoff.

## Acceptance checks

| ID | Check | Expected result |
| --- | --- | --- |
| A1 | Three original IFC placement markers with three independently specified control positions | All three pass. The command returns 0 and writes a receipt. |
| A2 | Add 0.20 m to the map easting of the same export | All three horizontal residuals are 0.20 m to within 0.001 m. The command returns 1. |
| A3 | Remove the map conversion, change units or use an unsupported context | The command returns 2. The receipt gives a reason. |
| A4 | Remove one marker, duplicate an ID or move one nested marker | The applicable rows identify the cause or deviation. A missing or unsupported row prevents whole-check pass. Other assessed rows remain in the receipt. |
| A5 | Supply bad CSV data or a malformed IFC file | The command gives a useful diagnostic and returns 3. |
| A6 | Exercise rotation, nested placement, scale and tolerance boundary | Match an independent reference within 0.001 m and match all expected decisions. |
| A7 | Repeat the command and exercise dry run | Equal inputs and arguments give the same JSON bytes. Both inputs remain unchanged. Dry run writes the receipt to standard output only. |
| A8 | Launch the installed environment from this root and check the saved cover and Git exclusions | Normal launch works. The cover opens at exact 16:9. Project-local evidence and imagery are ignored and absent from the index. |
