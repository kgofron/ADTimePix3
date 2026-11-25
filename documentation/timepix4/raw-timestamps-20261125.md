# TPX4 coarse timestamp boundary checks, 2026-11-25

## Scope

The saved-stream comparator uses the binary 16-bit coarse ToA observed in
Serval 4.3 TPX4 output. It does not decode Gray-coded ASIC packets or calculate
fine/ultra-fine timestamps, calibration, clustering or ToF.

The five fine-timestamp boundary/sentinel cases from the
[October sample analysis](raw-sample-20261022.md#timestamp-and-decoder-limitations)
remain open. The original temporary samples and diagnostic artifacts were not
available for this check. The changes below address a separately reproducible
weakness in the offline comparator, without claiming to resolve those cases.

## Reproduced failure

Previously the comparator selected the nearest 16-bit counter epoch to a
reference timestamp, then checked whether that result fit the packet bounds.
That choice could reject an unambiguous timestamp or accept an ambiguous one.

Synthetic examples below express all times in coarse 25-ns ticks; on disk,
packet MIN/MAX metadata use 1.5625-ns ticks and are converted to coarse units.

| Inclusive packet bounds | Stored binary ToA | Expected result | Previous result |
|---|---:|---|---|
| [0, 40000] | 32768 | 32768, the only candidate in bounds | Rejected after selecting -32768 |
| [100000, 140000] | 1696 | 132768, the only candidate in bounds | Rejected after selecting 67232 |
| [0, 90000] | 65535 | 65535, the only candidate in bounds | Rejected after selecting -1 |
| [0, 65536] | 0 | Reject: both 0 and 65536 fit | Accepted 0 without reporting ambiguity |

## Updated rule

Select the first nonnegative counter-epoch candidate at or above the packet's
coarse lower bound. Accept it only if it is within the upper bound and the
next candidate, 65536 ticks later, is outside that bound. Reject zero or
multiple candidates with diagnostic exit code 2.

Status timestamps continue to define shutter intervals. They no longer
force a nearest-reference epoch choice for pixel timestamps. The full stored
pixel word, stream, duplicate count, half-open shutter selection and file/TCP
comparison behavior are preserved. JSON reports identify the coarse policy.

The rule depends on the observed Serval packet MIN/MAX representation. It is
not an independent measurement of timestamp accuracy, and cannot recover an
epoch when multiple candidates fit. A rejected input must not be reclassified
as corrupt hardware data without investigating its representation.

## Reproduction

```sh
python3 test/test_compare_tpx4_raw.py
```

The initial nine hardware-free tests construct minimal synthetic binary-ToA chunks.
They cover zero words and duplicates, half-range boundaries in initial and
later epochs, an ordinary counter wrap on both chip halves, wide envelopes
with a unique solution, ambiguous/out-of-bounds values, comparison
multiplicity and CLI exit status. Before the fix, five tests failed or errored;
all nine pass with the updated rule. The tests also verify source captures
are unchanged by parsing. No vendor code or captured detector data is included.

The suite now contains 15 tests. Additional cases enumerate 294 combinations
of bounds and stored ToA against an independent counter-epoch oracle, verify
half-open shutter boundaries and visible trailing events, preserve file-only
partial frames with explicit full-frame opt-in, reject malformed containers,
and check CLI JSON and all three exit codes.

The test is included in portable CI validation. New saved-capture results
should record both the source hashes and comparator source commit; the old
file/TCP qualification reports were produced with the earlier algorithm.

## Next fine-timing work

1. Recover the historical raw sample or retain a new short, explicitly
   authorized capture with version information, hashes and acquisition bounds.
2. Reproduce the four reported coarse-wrap disagreements and one `-1` helper
   result, preserving the exact word and packet/status context for each.
3. Establish independent expected timestamps, including near-zero fine-rise
   subtraction, rollover and events near shutter boundaries. Vendor helper
   agreement alone is not an independent correctness check.
4. Only then define a production decoder contract and fixtures. Keep the
   diagnostic coarse comparator's claims separate from precision timing.
