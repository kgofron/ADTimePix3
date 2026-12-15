# TPX4 single-chip acceptance checklist

Status as of 2026-11-25. This is the executable qualification backlog for the
ADServal single-chip path. A checked item applies only to its stated evidence
and scope; it does not qualify a different server, hardware, rate or layout.

The baseline is TPX4 emulator 4.3.0, Serval 4.3.0-EXPERIMENTAL build 1966,
one 448×512 chip in the captured `UP` layout. Save the actual `/detector/tdc`
mapping: `-Dtdc=0` does not establish TPX4 TDC state. All four channel lists
were empty in a read-only check on 2026-11-25; see the
[TDC findings](tdc-histogram-20261125.md).
Record the actual command port; 50051 worked in the operator's
2026-11-25 startup, while 50001 was an earlier connection workaround.

## Current evidence

| Check | Evidence and status |
|---|---|
| Family and geometry | Automated protocol fixtures cover TPX4 detection and rectangular geometry. Live discovery readbacks must be saved for each qualification run. |
| Preview, Image and files | October operator checks confirmed Preview, latest Image, Last-N/accumulated views and Image/Preview/Raw file writing. These are bounded functional observations. |
| Cursor profiles | Operator confirmed both image-adjacent profiles on 2026-11-25 after processing `Stats1:StatsProfInit_`. Startup initialization was fixed in `c8bb4db`; a fresh-start check is still open. |
| Image count reconciliation | Operator screenshot on 2026-11-25 shows a retained 448×512 latest Image, 16 server images complete, 16 received Image messages and 16 accumulated frames. Server frame ID is 15; rolling occupancy and effective capacity are both 10. Detector is idle. This is one displayed-run observation, not independent event-loss accounting. |
| Sum view display | Operator reported meaningful images in both Last-N and accumulated-sum views on 2026-11-25. Functional display is confirmed; exact sum values and Clear/reset behavior remain open. |
| Raw file/TCP | Historical API tests matched 10.9 million events per output in 74 completed frames across 15 acquisitions. Interrupted frames were retained only in the file. This was not an IOC lifecycle or throughput test. |
| Coarse timestamp boundaries | Synthetic saved-stream tests exercise counter wraps, ambiguity and duplicate/zero words. See [timestamp work](raw-timestamps-20261125.md). |
| Fine timestamps | Open: the five previously reported vendor-helper boundary/sentinel cases need saved source data and independent expected timestamps. |
| TOF histogram | Blocked: tested Serval versions reject TPX4 histogram acquisition. The NDStats pixel-intensity histogram is a separate working function. |

## A0. Reproducible software baseline

Run from the repository root and retain each command's output and exit status:

```sh
python3 test/run_tpx4_acceptance.py --output-dir /path/to/persistent/baseline-run-id
```

The output directory must be new. The runner records the source commit,
working-tree state and source-file hashes, writes one log per check, and saves
`report.json` plus `report.md`. It returns nonzero for a failed check, missing
tool, timeout or absent/failed protocol TAP result, including when `make`
returns zero. On POSIX, a timed-out check's process group is terminated.
The protocol suite requires permission to bind isolated loopback sockets;
the runner never contacts the running Serval or IOC. Live acceptance and
fine timing remain explicitly open in the report.

The equivalent individual checks are:

```sh
git rev-parse HEAD
git status --short
make -C test runtests
python3 test/test_compare_tpx4_raw.py
python3 test/test_run_tpx4_acceptance.py
python3 -m unittest discover -s test -p 'test_image_*.py'
python3 test/validate_bob_xml.py
python3 test/validate_bob_prefix_macros.py
reuse lint
git diff --check
```

- [ ] Record the source commit, local diff, dependency versions, server build
  and SHA-256 hashes of the Serval/emulator JARs. Include actual startup commands.
- [ ] Retain a TAP summary containing `Result: PASS`; the local EPICS make
  wrapper can return zero even when the TAP runner reports a failure.
- [ ] Record Python skips explicitly. The Java/Jython display adapter check
  is skipped under CPython and does not establish JavaFX rendering.

## A1. Identity and initial configuration

Use a persistent evidence directory outside git. Keep large data, vendor
material and complete site configuration out of the repository. Retain a
small derived report, source hashes and test outcomes for review.

These snapshot commands only read the selected server:

```sh
SERVAL_URL=http://localhost:8081
TPX4_EVIDENCE_DIR=/path/to/persistent/qualification/run-id
mkdir -p "$TPX4_EVIDENCE_DIR"
curl --fail --silent --show-error --max-time 5 "$SERVAL_URL/dashboard" \
  > "$TPX4_EVIDENCE_DIR/dashboard.json"
curl --fail --silent --show-error --max-time 5 "$SERVAL_URL/detector" \
  > "$TPX4_EVIDENCE_DIR/detector.json"
curl --fail --silent --show-error --max-time 5 "$SERVAL_URL/server/destination" \
  > "$TPX4_EVIDENCE_DIR/destination.json"
caget -w 3 TPX4-TEST:cam1:ServalConnected_RBV \
  TPX4-TEST:cam1:DetConnected_RBV TPX4-TEST:cam1:DetectorFamily_RBV \
  TPX4-TEST:cam1:ChipType_RBV TPX4-TEST:cam1:MpxType_RBV \
  TPX4-TEST:cam1:NChips_RBV TPX4-TEST:cam1:PixCount_RBV \
  TPX4-TEST:cam1:MaxSizeX_RBV TPX4-TEST:cam1:MaxSizeY_RBV
```

- [ ] Both connection readbacks are true; discovery reports TPX4, MpxType 7,
  one chip, 229376 pixels and dimensions 448×512.
- [ ] Save detector, destination, measurement and TDC configuration before
  any test that changes settings, and compare them after restoration.
- [ ] Confirm initial destination is Preview 0 only, TCP `jsonimage`; read
  its actual applied port rather than assuming 8089 remained available.
- [ ] On a fresh IOC start, confirm Stats1 callbacks, statistics, centroid
  and profiles are enabled after autosave. No manual initializer is needed.

Channel Access discovery must select the intended IOC. A connection timeout
is an incomplete check, not a false detector readback or a pass.

## A2. Preview, profiles and Image

The remaining run cases change acquisition or configuration. Execute them
in an agreed idle window on the selected emulator or detector. Record each
case's requested settings, start/stop times, observations and restored state.

- [ ] Preview: start a finite acquisition and observe new PVA frames, Stats1
  callback counts and nonempty horizontal/vertical cursor profile arrays.
  Move each cursor and verify the corresponding trace changes.
- [ ] Check the asymmetric image pattern and cursor positions against the
  top-left origin, X increasing right and Y increasing down. Confirm profile
  lengths of 448 and 512 for this orientation.
- [x] Record the operator's observed Image count reconciliation: server,
  received and accumulated counts are all 16, with a retained latest frame
  and rolling occupancy/capacity both 10 (2026-11-25 screenshot).
- [ ] Repeat counter reconciliation during the controlled acceptance sequence,
  including NDArray callbacks. Keep detector frame completion, received Image
  frames and callback counters separate and explain any discrepancy.
- [x] Operator functional display check: latest Image is visible in the
  supplied screenshot; Last-N and accumulated-sum views both produce
  meaningful images (2026-11-25 operator report).
- [ ] In a controlled Image 0 run with integration size 1, verify exact sum
  values, Clear/reset behavior and retention after Stop for each view.
  Use `ImgFramesReceived_RBV` for Image delivery accounting.
- [ ] Confirm Preview and Image dimensions/counters do not overwrite one
  another. Record actual wire header, byte order and payload size.
- [ ] Exercise Image, Preview and Raw file destinations separately and
  together. Check native directories, explicit `file:/` URIs and file names.

## A3. IOC lifecycle and recovery

Proposed bounded acceptance sequence; declare any changes to it in the report:

| Case | Procedure | Pass evidence |
|---|---|---|
| Finite repeats | Ten runs of three 100-ms frames through the IOC | Each run reaches idle within 5 s of its expected completion; requested/server/received counts reconcile. |
| Explicit stops | Three runs requesting 100 × 100 ms; stop after at least three completed frames | Idle within 5 s of Stop, workers stop, completed data remain inspectable, and the next acquisition succeeds. |
| Longer finite runs | Ten 200-ms frames, then 25 × 200 ms | Correct completed frames; no unexplained stalls or stream errors. |
| Destination reuse | Repeat acquisition without changing the TCP destination/port between runs | Receivers reconnect and deliver data on each run. The October API harness used fresh listeners and did not establish this. |
| Serval recovery | While idle, restart the test Serval, refresh discovery, reapply destination, then acquire | Readbacks recover, destination is explicitly restored, and new frames arrive. Automatic reconnect is read-only. |
| Sustained operation | At least ten minutes at a declared rate and stream mix | Measured rates, resource use, losses and stop time remain within predeclared limits. Record storage capacity before capture. |

- [ ] Save status, counter, error and timing evidence for every case, including
  failures. Do not infer IOC worker behavior from successful HTTP API tests.
- [ ] Restore original settings, verify final idle state and demonstrate a
  successful normal Preview acquisition after any intentional failure test.

## A4. Raw-data integrity and timing

- [ ] Retain a short simultaneous raw file/TCP pair, version information,
  frame settings, source hashes and applied destination.
- [ ] Compare matching completed shutters using:

  ```sh
  python3 test/compare_tpx4_raw.py capture/raw.tpx4 capture/tcp.bin > comparison.json
  ```

- [ ] For an explicit stop in 100-ms frames, also run:

  ```sh
  python3 test/compare_tpx4_raw.py --frame-period-25ns 4000000 \
    capture/raw.tpx4 capture/tcp.bin > full-frames.json
  ```

  Preserve the default comparison's interval mismatch as evidence. The
  opt-in full-frame comparison does not establish whole-capture equivalence.
- [ ] Require zero selected-event differences and record excluded intervals,
  trailing events and packet-ID discontinuities. Stored packet IDs and zero
  dropped-frame counters do not establish firmware-level completeness.
- [ ] Reproduce the historical fine-timestamp edge cases with saved inputs
  and an independent reference. Resolve counter wraps, subtraction near zero,
  helper sentinels and shutter-boundary assignment before accepting fine ToA.
- [ ] Account independently for generated/received events at higher rates.
  The comparator retains event multisets in memory and is for short captures.

## A5. Compatibility and deferred gates

- [ ] Repeat TPX3 and MPX3 Preview, acquisition and file-destination smoke
  checks after the shared destination normalization changes. Portable protocol
  fixtures do not replace those family-specific IOC checks.
- [ ] Qualify physical TPX4 behavior separately from emulator results.

Keep TPX4 masks, PixelConfig comparison and BPC/DACS upload blocked until bit
definitions, coordinate mapping and writable formats are verified. Additional
orientations, multi-chip geometry, sustained throughput, TDC/TOF and histogram
receivers each require their own acceptance evidence.

This checklist supplies the single-chip qualification evidence for the
proposed `timepix4-setup` roadmap. Readout selection, shared event/timing
interfaces, clustering, tiled-array VENUS integration and user commissioning
remain separate work packages with their own owners and acceptance gates.

## Execution record, 2026-11-25

- Software baseline: 407 C++ protocol checks passed with loopback socket
  access; 15 raw-comparison tests and eight acceptance-runner tests passed;
  14 image-display tests ran with
  one Jython-specific skip. BOB XML/macro checks and REUSE lint passed.
- Operator evidence: both cursor profiles appeared after Stats1 initialization.
  This does not close the fresh-start test or the full IOC lifecycle sequence.
- Further operator screenshot: latest Image view displays a 448×512 ToT
  raster, destination applied and processing enabled. Server completion,
  received messages and accumulated frames all read 16; server Image frame
  ID is 15. Requested N, effective capacity and rolling occupancy are all 10,
  with retention/numeric statuses OK. The display shows Idle and 0 Hz.
  This records the visible counters and retained frame; it does not verify
  sum pixel values, Clear/reset, NDArray callbacks or wire-level completeness.
- Operator then tested Last-N and accumulated-sum views and reported that
  both provide meaningful images. This confirms functional display in all
  three Image views; arithmetic validation and Clear/reset remain open.
- The A1–A5 acceptance campaign remains incomplete; the operator observations
  above cover only their stated checks.
- Historical raw source files under the documented October `/tmp` paths were
  unavailable. Their reports and hashes remain historical evidence, not a
  rerun of those captures with the updated comparator.
- The operator's suggested `/media/nvme/tpx4` directory was present but empty.
  No new acquisition was started to populate it.
