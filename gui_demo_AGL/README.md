# FAIRY Agronomic Workspace

The local Web app has 20 L3-mini entry points. The branch supplies the UI, server and replay code. A separate private ZIP supplies the recorded runs, Oracle workflows, PDFs, evidence indexes, covers and crop illustrations. The app opens on the user's own computer. The Git checkout and the ZIP can be distributed independently.

## Run after cloning

From the root of the FAIRY checkout on macOS or Linux, with Python 3.12 and uv installed:

```sh
uv sync --frozen
.venv/bin/python -B gui_demo_AGL/bundle.py install /path/to/fairy-agl-data-v1.zip
./gui_demo_AGL/start.sh
```

Open **http://127.0.0.1:4178**. Press Ctrl-C in the launcher terminal to stop. Use `./gui_demo_AGL/start.sh --port 4179` to choose a different local port, or set `AGL_PYTHON` to an existing interpreter with the repository's locked dependencies. An internet connection is needed to fetch uncached dependencies on first setup.

The launcher accepts a DeepSeek API key through a hidden terminal prompt or the `DEEPSEEK_API_KEY` environment variable. Press Enter to use the farm, workflow and library without a key. The star editor displays the key requirement. To enable it later, stop the server and restart the launcher. It keeps the key in process memory. When a user requests a proposal, the backend sends DeepSeek the selected step IDs, their tool names and inputs, and the user's instruction. The default model is `deepseek-flash`; set `AGL_DEEPSEEK_MODEL` to select another DeepSeek tool-calling model.

## Prepare the private ZIP

In the maintainer checkout, the source collection lives in `gui_demo_AGL/additional-data-sources/`. The runs are read from the selected B-mode batch ending in `DkOhBQ` under `validation_runs/`. The package includes the archived inputs needed for replay and rebuilding both indexes.

```sh
.venv/bin/python -B gui_demo_AGL/run_data.py
.venv/bin/python -B gui_demo_AGL/knowledge.py
.venv/bin/python -B gui_demo_AGL/bundle.py check
.venv/bin/python -B gui_demo_AGL/bundle.py build
```

The default output is `gui_demo_AGL/dist/fairy-agl-data-v1.zip`. To produce a later release, pass a new ZIP filename to `build`. The builder prints the archive's SHA-256 for sharing with recipients. The application directory's Git ignore rules cover private data, archives, design examples and local edit history. The installer checks all member digests and the fixed scenario catalog before activating a pack. Installation and edited versions stay inside `gui_demo_AGL/`. Restart the app after importing another pack.

`bundle.py paths` prints the active library and archived inputs. In an imported checkout the library is `additional-data-sources/installed/<pack-id>/library/` and archived inputs are under its sibling `archive/`. A previous pack and its saved edits stay on disk when a new one is activated. A saved edit checks its source hashes before opening.

## Extend the library

Work in the active library printed by `bundle.py paths`. The fixed entry points are listed in `scripts/fullseason/l3_mini_20_scenario_ids.txt`.

- **Additional PDF**. Put the original PDF in `pdfs/` and its metadata and page-level evidence in `knowledge-extensions/pdfs/<id>.json`. Use a new four-digit source ID. Each field-specific record needs an English value, its applicability conditions, the evidence kind and the PDF page number (first page is 1).
- **Additional L3**. Put a native FAIRY execution workflow in `knowledge-extensions/l3/workflows/` and its descriptor in `knowledge-extensions/l3/<scenario_id>.json`. Use a unique candidate ID. The descriptor supplies the title, stress, cultivar(s) and workflow filename. The candidate participates in the scenario ranking and the Top 1 comparison.
- After adding sources, run `knowledge.py` and `bundle.py check`, then build the new ZIP. Generating new covers uses Poppler's `pdftoppm` or the optional Python packages `pypdfium2` and `Pillow`. Recipients can use the prebuilt covers immediately.

Minimal record shapes, with placeholders for source-backed values:

```json
{"source_id":"9001","title":"<English source title>","file":"paper.pdf","date":"2026","records":[{"record_id":"9001-depth","field":"depth","value":"<source value and unit>","conditions":"<location, crop and management conditions>","kind":"Regional guidance","page":4}]}
```

```json
{"scenario_id":"my_l3_candidate","title":"<English title>","crop":"Soybean","cultivars":["Heinong 84"],"stress":"<scenario stress description>","oracle_file":"my_l3_candidate.json"}
```

The five evidence fields are `crop`, `cultivar`, `spacing`, `depth` and `width`. The built indexes are `indexes/runs.jsonl`, `indexes/l3_neighbors.jsonl` and `indexes/agronomic_evidence.jsonl`. The initial comparison pool comprises 70 non-mini Oracle executions. The evidence cards retain source pages and distinguish study conditions from production guidance.

## Explore and edit

**Farm plots.** Drag to orbit the 3D field, scroll to zoom, and click a ridge or equipment to inspect it. Use the action timeline to select or play a tool call. In both views, moving equipment illustrates the recorded operation. For a partial pass, the highlighted ridges follow the recorded coverage. The illustrated paths and equipment positions are schematic.

The 3D inspector compares the selected ridge and step with the same ridge and step in **Original run**. A changed parameter has a pale blue background. Beside the current value, the **Δ Original** label shows the change in the parameter's own unit, such as **Δ Original +2.9 cm** for seed spacing. Increases appear in dark blue and decreases in gray. Select a parameter to read its supporting sources.

**Season result** reveals **Yield preserved** and **KTC** at the final call. Yield preserved is the recovered yield as a percentage of the Oracle's recovered yield. It equals 100% minus the recorded recovered yield loss and can exceed 100% when the run recovers more than the Oracle. Both scores show relative change from **Original run** beside the current value. For example, a rise from 49.96% to 53.64% displays **Δ Original +7.37%**. When the original score is zero, a change is shown in percentage points (pp).

**Agent tools.** The chronological sequence spans app lanes. Select an app to isolate its calls and show omissions. Select it again to restore the full sequence. Hover or select a call to inspect its JSON. **Most relevant** shows the current workflow and the **Relevant execution** for the first ranked comparison scenario. The comparison pool currently contains executed Oracles. The numeric Oracle baseline in Farm plots comes from the current scenario.

**Knowledge·Guidance.** The Agronomic Library places the current scenario at the centre of the sphere. Higher-scoring candidates sit on inner layers. **Top k** changes the emphasis while keeping the nodes in place. In **Default**, the score measures similarity between scenarios. Choose a parameter such as **Sowing depth** to see PDFs ranked by the applicability of their evidence to that field. Drag to rotate and scroll to zoom. Select a node or use the ranked selector, then expand **Open Oracle record** to read the formatted source JSON or **Open PDF** to read from the cited page.

**Workflow editor.** Open the star and choose **This step**, **Select steps**, **All planting calls**, or **Planting + replanting**. The selection uses the version currently open. **Previously successful only** restricts a batch to calls that succeeded in that version. Leave it unchecked to include recorded tool errors. Review the selected IDs, tools, ridges and recorded statuses before requesting a proposal. An instruction such as “Set the spacing of all selected steps to 7.9 cm” applies to initial sowing and replanting using the argument name of each tool. The proposal displays each old and new value. Changing the selection or instruction requires a fresh proposal.

**Save & replay** checks the selected changes as a group. The engine verifies the unedited terminal state, per-step error status and archived scores, then replays the entire original action sequence with the new arguments. Each call's outcome can change. Later steps can overwrite an earlier edit. A successful batch is saved as one version under `local-state/variants/<run-id>/<version-id>/` with `patch.json`, `replay.jsonl`, `metrics.json` and `status.json`. Use **Version** to revisit it or return to **Original run**. Previously saved single-step versions can also serve as the parent of a batch.
