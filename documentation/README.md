# ADServal documentation index

Technical notes for the unified **ADServal** areaDetector module (shipped as **ADTimePix3**): established **TimePix3** and **Medipix3** support plus experimental single-chip **Timepix4** integration. Naming: [NAMING.md](NAMING.md). Sphinx release docs and screenshots: [`docs/ADTimePix3/`](../docs/ADTimePix3/).

## Medipix3

Merged in **R1-7-0** (August 2026). See **[medipix3/](medipix3/)** and [NAMING.md](NAMING.md) (integration history).

| Document | Description |
|----------|-------------|
| [medipix3/integration.md](medipix3/integration.md) | MPX3 IOC profile, emulator, calibration, preview |
| [medipix3/preview-dual-threshold.md](medipix3/preview-dual-threshold.md) | Dual-threshold preview (vendor notes, plan) |

## Timepix4 (experimental)

| Document | Description |
|----------|-------------|
| [timepix4/README.md](timepix4/README.md) | Captured single-chip contract and qualification boundary |
| [timepix4/integration.md](timepix4/integration.md) | Conservative IOC/Phoebus profile and evidence workflow |
| [timepix4/acceptance.md](timepix4/acceptance.md) | Single-chip acceptance cases, evidence status and remaining gates |
| [timepix4/raw-timestamps-20261125.md](timepix4/raw-timestamps-20261125.md) | Coarse timestamp boundary regression and fine-timing follow-up |

## Shared driver documentation

| Document | Description |
|----------|-------------|
| [ACCUMULATION_CAPACITY.md](ACCUMULATION_CAPACITY.md) | Bounded Img/PrvHst rolling windows, capacity formula, operator checks |
| [NUMERIC_RANGE_CONTRACT.md](NUMERIC_RANGE_CONTRACT.md) | Unsigned count types, saturation, alarms, units, and compatibility |
| [SECURE_DEPLOYMENT.md](SECURE_DEPLOYMENT.md) | Calibration-root containment, destination allowlists, credentials, and EPICS ASG guidance |
| [PROCESSED_IMAGE_FILE_SAVING.md](PROCESSED_IMAGE_FILE_SAVING.md) | NDArray addresses, file plugins, WriteProcessedImg/Hst |
| [TCP_PERFORMANCE_LIMITS.md](TCP_PERFORMANCE_LIMITS.md) | TCP/jsonimage streaming limits |
| [COORDINATE_MAP.md](COORDINATE_MAP.md) | TPX3/MPX3 chip layouts, BPC index ↔ image coordinates, and requirements for future TPX4 mapping |
| [PIXELCONFIG_BPC_DIFF.md](PIXELCONFIG_BPC_DIFF.md) | Live PixelConfig vs on-disk BPC |
| [MASKED_PIXELS_JSON_AND_STREAMING.md](MASKED_PIXELS_JSON_AND_STREAMING.md) | Masked-pels JSON export |
| [PRVIMG_METADATA_RECOMMENDATIONS.md](PRVIMG_METADATA_RECOMMENDATIONS.md) | PrvImg frame metadata PVs |
| [PERFORMANCE_ANALYSIS.md](PERFORMANCE_ANALYSIS.md) | General performance notes |
| [8chip-migration.md](8chip-migration.md) | Eight-chip / dual-SPIDR (TPX3-origin; MPX3 may use 8-chip BPC) |

## Timepix3–oriented

| Document | Description |
|----------|-------------|
| [HISTOGRAM_PERFORMANCE_ANALYSIS.md](HISTOGRAM_PERFORMANCE_ANALYSIS.md) | ToF / PrvHst histogram performance |
| [PVA_FLICKERING_DIAGNOSIS.md](PVA_FLICKERING_DIAGNOSIS.md) | PVA flicker with histogram channel |
| [TimePix3_pipeline_48_64_96.svg](TimePix3_pipeline_48_64_96.svg) | Readout stack diagram (editable) |

## Upstream ASI packages

Serval HTTP and the manual stay in this tree. Raw-word decode and the Luna clustering comparison stay in tpx3events `docs/ASI_VENDOR_REFERENCES.md`.

| Item | Where |
|------|--------|
| Live API while Serval is up | `http://localhost:8081/docs/` and `http://localhost:8081/openapi.json`. On 2026-10-22 that process reported **4.3.0-EXPERIMENTAL**. |
| `PUT /detector/tdc` (`putTdcSpec`) | Timepix4 column map (x = 0..447 for TDC1–TDC4). |
| `PUT /measurement/config/timeofflight` | Timepix3 preview ToF (`TdcReference` substring of `PN0123`). This is Serval’s histogram gate, not the raw-stream ToF label. |
| Unpacked 4.1.7 drop, not started | `/epics/util/tpx3/20260828_ASI_Server_4.1.7_TPX3/` — JAR, `release_notes.txt`, Python examples, manual PDF still marked **V4.1.3**. |
| Python examples | `examples/tpx3/` in that drop (`tpx3_example_01`–`05`). `readme.txt` still mentions Serval 3 and port 8080. |

## Project

| Document | Description |
|----------|-------------|
| [NAMING.md](NAMING.md) | ADServal vs legacy ADTimePix3; migration; repo history |
| [CONTRIBUTING.md](CONTRIBUTING.md) | License, REUSE, contribution notes |
| [MIGRATION_SUPPORT2.md](MIGRATION_SUPPORT2.md) | support2 migration checklist |
| [OPTIMIZATION_SUMMARY.md](OPTIMIZATION_SUMMARY.md) | Serval HTTP / fileWriter refactor history |
| [SIGSEGV_ON_EXIT.md](SIGSEGV_ON_EXIT.md) | IOC exit segfault notes |
