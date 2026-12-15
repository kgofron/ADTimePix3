# TPX4 TDC configuration and histogram findings, 2026-11-25

The operator correctly questioned the earlier claim that `-Dtdc=0` disables
TPX4 TDC generation. That interpretation was not supported by the installed
TPX4 emulator. Its TDC configuration and Serval's preview TOF histogram path
are separate controls with separate acceptance requirements.

For comparison, the TPX3 emulator's help explicitly defines `tdc` as an
enable-with-offset option, in 260 ps units, disabled when unspecified. With
synthetic hits enabled, `-Dtdc=0` means enabled with zero offset on that TPX3
path. Its semantics must not be transferred to the TPX4 generator.

## Installed emulator options

The installed TPX4 emulator 4.3.0 reports this in `--help`:

> --tdcPeriod: Nanoseconds between injected TDC hits. TDC pixels are selected via the detector TDC config. Defaults to: 1000000 (1 kHz)

The documented command-line option goes after the JAR name:

```sh
java -jar /path/to/tpx4Emulator-4.3.0.jar --tdcPeriod=1000000
```

Inspection of this installed `Tpx4Emulator` / `Tpx4Replay` startup and
generation path found no use of the JVM property `tdc`. In this path,
`-Dtdc=0` neither selects channel zero nor disables generation. The launcher
reads `tdcPeriod`; `-DtdcPeriod=1000000` before `-jar` supplies the same period.
The default already supplies 1 ms; zero is not a supported disable value for
`tdcPeriod`. The generator injects into its configured TDC pixel list and
does nothing when that list is empty. Pixel masks also affect injection.
No running process was restarted or reconfigured for this check.

## Four detector TDC mappings

The CERN paper
[Timing performance of the Timepix4 front-end](https://cds.cern.ch/record/2807008/files/2203.15912.pdf)
describes four external digital-pixel inputs, two per chip half, routed to
edge superpixels according to double-column parity. Superpixel configuration
and pixel masks determine which timing pixels are active. The
[SPIDR4 API reference](https://spidr4.nikhef.nl/docs/html/reference/grpc.html)
documents the underlying pixel and superpixel-group configuration. This
supports the operator's description of pixels serving as timing references.

The TPX4-specific API is `GET` / `PUT /detector/tdc`, with JSON arrays named
`TDC1`, `TDC2`, `TDC3` and `TDC4`. Array entries are chip X columns in
0..447. The installed 4.3.0 mapping helpers report:

| Channel | Chip edge and native row indices | Valid X columns |
|---|---|---|
| TDC1 | TOP, 508..511 | `x % 4` is 2 or 3 |
| TDC2 | TOP, 508..511 | `x % 4` is 0 or 1 |
| TDC3 | BOTTOM, 0..3 | `x % 4` is 0 or 1 |
| TDC4 | BOTTOM, 0..3 | `x % 4` is 2 or 3 |

These are the helper's native coordinates and edge names, before any display
orientation. Selecting one column also selects its partner `x ^ 1`: the
helper identifies eight positions, two columns by four edge rows. The API
selects groups of edge pixels; pixel masks further restrict active positions.
A valid example selecting one column pair for each channel is:

```json
{"TDC1":[2],"TDC2":[0],"TDC3":[0],"TDC4":[2]}
```

This example passed the installed server's `TdcSpec` constructor validation
offline; it was not applied to the running system. Mapping helpers in the
emulator and server JARs are byte-identical. Offline calls to their public
helpers confirmed the table, column-pair expansion and empty-map behavior.

A read-only call to the running Serval on 2026-11-25 returned:

```json
{"TDC1":[],"TDC2":[],"TDC3":[],"TDC4":[]}
```

Thus no timing pixels were selected through this API at that observation.
That does not reconstruct the settings of the October acquisitions.
The 4.3 release notes list emulator TDC support (GEN2-648), live TPX4 TDC
rates (GEN2-646) and a TDC3/TDC4 endpoint swap fix (GEN2-651). The older
4.1.6 OpenAPI column residues for TDC3/TDC4 differ from the installed 4.3.0
helpers, so use version-specific mappings.

## Why the TOF histogram still rejects acquisition

The previously recorded Serval 4.1.6 and 4.3.0 startup failures remain valid
observations. Both accepted TCP `jsonhisto` / `tof` destination settings and
then rejected measurement start with:

```text
Histopars can only be defined for TPX.
```

Inspection of the installed Serval 4.3.0 `DataMeasurement.createChannels`
method identifies the condition: the preview histogram branch requires a
`Tpx3PipelineBuilder`. Otherwise it throws that exception. This check concerns
the processing pipeline's type, not whether a TDC reference has arrived or
whether a TPX4 column list is empty. Changing TPX4 TDC settings cannot satisfy
that type check in this installed build.

The `/measurement/config/timeofflight` schema is still labelled TPX3. Its
`PN0123` edge/stream reference syntax must not be assumed to configure the
four TPX4 column maps. The working NDStats histogram of image pixel values
is also distinct from this Serval TOF histogram destination.

## Shared histogram output and TPX4 processing

The operator proposed that the histogram channel could stay the same while
its signal source and processing differ. Further inspection supports that
architecture. `HistogramChannel.enqueue` consumes already computed bin
arrays and histogram metadata from `FrameEvent.outHistograms`, then queues
them for `TcpHistogramSender`. This sender path does not interpret TPX4
timing pixels or compute TOF. The acquisition rejection occurs earlier,
during channel/pipeline setup.

The installed TPX4 processing path snapshots `/detector/tdc` into a
`Tpx4TdcPixels` map. Its `Tpx4StatisticsProcessor` recognizes matching edge
pixel words in the detector packet stream and increments per-channel TDC
event counts. Thus the timing reference arrives as a pixel event in the
detector stream; the histogram TCP destination carries the processed bins.
The existing recognition/counting path establishes TDC-rate support, not
TOF subtraction and histogram production.

There are TOF-related enum values and setters in the TPX4 classes, but they
do not establish a connected implementation. Offline calls to
`Tpx4FrameMode.createPixelCollectorFactory(PixelCollectorContext[])` returned:

| Requested mode | Default TPX4 collector factory |
|---|---|
| `COUNT`, `TOT`, `TOA` | Present |
| `TOF`, `TOT_TOF` | Absent (`null`) |

The probe only requested factories; it did not create a pipeline, open
network sockets or acquire data. In the inspected builder, `tofTdcReference`
is assigned by its setter but is not read by the build path. The REST
histogram setup assigns reference/binning parameters through the TPX3
builder. These findings identify missing TPX4 processing connections beyond
the initial type check; removing that check alone would not supply a TOF
collector.

The intended connection can therefore preserve the histogram destination
contract:

```mermaid
flowchart LR
    A[TPX4 detector event stream] --> B[Identify timing pixels and ordinary hits]
    B -. Required TOF processing .-> C[Match reference timestamps and bin time differences]
    C --> D[Shared histogram channel and TCP output]
```

The dotted connection denotes processing that is not connected in this
installed default TPX4 path. A server implementation or an external event
processor would need to qualify reference-channel selection, timestamp
units/wraps, event ordering and bin accounting. Reuse of the channel contract
does not establish compatibility of the current IOC receiver's timing units
or framing; those still require qualification.

The next TDC acceptance step is a bounded emulator capture with saved and
restored settings, a validated nonempty `/detector/tdc` map, and measured TDC
rates/raw timing pixels. A working TPX4 TOF histogram additionally needs a
supported server processing path or a separately qualified event processor.
No new acquisition or operational setting change was performed here.

## Evidence scope

The exact installed-build findings come from local `--help`, read-only
bytecode inspection, offline calls to public mapping/validation helpers,
release notes and one read-only API request. Public references above support
the chip's timing-input architecture. No vendor implementation code or JAR
is redistributed.
They qualify these installed artifacts, not every artifact named 4.3.0:

| Artifact | SHA-256 |
|---|---|
| `tpx4Emulator-4.3.0.jar` | `b75de350612802c986622cb9faeb0b2790040923e71919de3207f260c7690dfb` |
| `serval-4.3.0.jar` (build 1966) | `95c78738cca4025ea2c23d1f99eb61c89b407771d8a334f48b6c18faa2be5df5` |

The installed release notes are in the vendor 4.3.0 distribution's
`release_notes.txt`; the relevant entries are GEN2-648, GEN2-646 and GEN2-651.
Historical histogram tests are recorded in
[the integration report](integration.md#emulator-qualification-2026-10-21)
and [the Serval 4.3 check](integration.md#serval-43-qualification-2026-10-21).
