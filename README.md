# Pramaan

Pramaan is a prototype for helping officers review crop-loss claims after a disaster. It brings parcel, satellite, and community evidence into one packet, points out missing information, and leaves the final decision with the officer.

## Run the prototype

From this folder, start a local web server:

```sh
python3 -m http.server 8000
```

Open [http://localhost:8000](http://localhost:8000) in a browser. The local server lets the page load the included `dummy_claims.json` and `satellite.json` files automatically. If you open `index.html` directly, the app uses its built-in fallback claims; you can still load a satellite JSON file with the upload control.

## Try the demo

1. Choose a claim tab. The included first two records have oral-lease tenure and demonstrate cultivation evidence review when land-title papers are missing.
2. Review the parcel and flood panel and the crop-growth chart.
3. In **Witness statements**, add a neighbour or village official. Relative and same-phone statements do not count as independent witnesses.
4. Choose **Simulate tampering** to see the hash-chain integrity check fail. Choose **Reset claim** to restore the selected case.
5. Review the four-question evidence packet and record an officer next step. **Print packet** opens the browser print dialog; the page can also be saved as a PDF there.

Use **Dark mode / Light mode** in the header to change the page theme. The selection is remembered in the browser.

## Sample claim data

`dummy_claims.json` contains fictional claims used by the interface. `generate_dummy.py` can generate a fresh set with a Gemini API key. It writes over `dummy_claims.json` in the current folder.

```sh
pip install google-genai pydantic
export GEMINI_API_KEY="your_api_key"
python generate_dummy.py
```

The generator is optional; the included JSON file is enough to run the prototype. Do not put real claimant information into this generator.

## What the evidence questions mean

1. **Right parcel?** Checks whether the claim location matches the claimed land parcel.
2. **Cultivated before?** Uses pre-disaster crop greenness and witness statements as evidence of cultivation.
3. **Hit, and when?** Uses radar observations to estimate floodwater and its timing.
4. **How severe?** Compares post-event crop greenness with nearby unaffected control land.

The sample parcel drawing is schematic: the white outline stands for the claimed parcel, the dashed inset stands for the pixels analyzed away from the boundary, and blue stands for a simulated flood overlay. It is not a real map.

## Evidence grades

- **Grade A · Evidence complete:** all four questions are supported by the prototype's checks.
- **Grade B · Gaps to close:** each question has some evidence, but at least one is partial.
- **Grade C · Needs inspection:** at least one question has no supporting evidence yet.
- **Integrity failed:** a witness record no longer matches its hash chain. This overrides the grade.

Grades describe evidence completeness only. They do not decide eligibility, land ownership, or payment.

## Satellite data

The browser does not connect to Earth Engine live. The tab is named **Pre-generated satellite example** to make that clear. `satellite.json` is a pre-generated export from the example coordinates and dates in `pramaan_gee.py`, near Shirol, Kolhapur. It contains Sentinel-2 NDVI readings and a before-event preview. For this example, the selected dates do not provide both dry-reference and flood-window Sentinel-1 scenes, so the flood estimate and unaffected control readings are unknown. The interface shows those gaps instead of treating missing data as zero.

`pramaan_gee.py` can query Earth Engine separately and write JSON for the browser to display. The browser does not start that script or make live Earth Engine requests. Connecting the app to an API that runs the satellite processing is a future integration step.

To regenerate the file, install `earthengine-api` and `requests`, authenticate Earth Engine, then run:

```sh
python pramaan_gee.py YOUR_CLOUD_PROJECT_ID
```

Replace the example coordinates and dates with an authorized pilot parcel and event window before using this workflow for a real assessment.

## Current prototype limits

- Sample claims, parcel matches, and flood overlays are simulated.
- The included satellite example has no cadastral boundary, radar flood estimate, or unaffected control readings.
- NDVI thresholds are illustrative and need calibration against local crops, seasons, and field-verified claims.
- The witness hash chain detects edits in this browser session. It does not authenticate identity, provide digital signatures, or persist an audit record.
- There is no backend, database, offline synchronization, SMS/IVR intake, or production access control yet.

## Project files

- `index.html` — browser prototype and demo interactions.
- `dummy_claims.json` — fictional claim records loaded by the browser.
- `generate_dummy.py` — optional generator for fictional claim records.
- `pramaan_gee.py` — Earth Engine export script for one parcel.
- `satellite.json` — generated example satellite data loaded by the prototype.
