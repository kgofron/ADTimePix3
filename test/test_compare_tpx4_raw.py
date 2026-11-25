#!/usr/bin/env python3
"""Synthetic saved-stream checks; no Serval, IOC, or vendor package needed."""

from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

import compare_tpx4_raw as raw


def write_words(path, words, stream=0):
    payload = struct.pack("<" + "Q" * len(words), *words)
    path.write_bytes(struct.pack("<4sBBH", b"TPX4", stream, 0, len(payload)) + payload)


def write_capture(path, coarse_times, minimum, maximum, stream=0):
    """Write an independently specified binary-ToA diagnostic capture."""
    top = stream << 63
    words = [top | (252 << 55), top | (225 << 55) | minimum]
    words.extend(top | ((toa % 65536) << 30) for toa in coarse_times)
    words.extend([
        top | (226 << 55) | (maximum + 1),
        top | (253 << 55),
        top | (254 << 55) | (minimum * 16),
        top | (255 << 55) | (maximum * 16),
    ])
    write_words(path, words, stream)


def write_shutters(path, intervals, times):
    words = [252 << 55]
    for start, stop in intervals:
        words.append((225 << 55) | start)
        words.extend((toa % 65536) << 30 for toa in times if start <= toa < stop)
        words.append((226 << 55) | stop)
    words.extend((toa % 65536) << 30 for toa in times
                 if not any(start <= toa < stop for start, stop in intervals))
    maximum = max([stop for _, stop in intervals] + times)
    words.extend([253 << 55, 254 << 55, (255 << 55) | (maximum * 16)])
    write_words(path, words)


class SavedTimestampTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "synthetic.tpx4"

    def check_times(self, times, minimum, maximum, stream=0):
        write_capture(self.path, times, minimum, maximum, stream)
        original = self.path.read_bytes()
        capture = raw.read_capture(self.path)
        actual = sorted(toa for (_, toa, _), count in capture.events.items()
                        for _ in range(count))
        self.assertEqual(actual, sorted(times))
        self.assertEqual(self.path.read_bytes(), original)
        return capture

    def test_zero_word_and_duplicate_events_are_preserved(self):
        capture = self.check_times([0, 0, 1, 15], 0, 20)
        self.assertEqual(capture.events[(0, 0, 0)], 2)

    def test_exact_half_wrap_has_a_unique_packet_bounded_solution(self):
        self.check_times([32767, 32768, 32769], 0, 40000)

    def test_half_wrap_in_a_later_epoch(self):
        self.check_times([132767, 132768, 132769], 100000, 140000)

    def test_crosses_the_16_bit_counter_wrap(self):
        for stream in (0, 1):
            with self.subTest(stream=stream):
                self.check_times([65530, 65535, 65536, 65550], 65530, 65550, stream)

    def test_wide_envelope_can_still_identify_one_candidate(self):
        self.check_times([65535], 0, 90000)

    def test_multiple_candidates_are_rejected(self):
        write_capture(self.path, [0], 0, 65536)
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            raw.read_capture(self.path)

    def test_out_of_bounds_time_is_rejected(self):
        write_capture(self.path, [400], 100, 200)
        with self.assertRaisesRegex(ValueError, "out-of-bounds"):
            raw.read_capture(self.path)

    def test_comparison_preserves_multiplicity_across_a_wrap(self):
        left = self.check_times([65535, 65535, 65536], 65530, 65550)
        right = self.check_times([65535, 65536], 65530, 65550)
        report = raw.compare(left, right)
        self.assertFalse(report["equivalent_within_selected_shutters"])
        self.assertEqual(report["selected_left_only"]["events"], 1)
        self.assertEqual(report["selected_right_only"]["events"], 0)

    def test_cli_rejects_ambiguous_input(self):
        write_capture(self.path, [0], 0, 65536)
        result = subprocess.run(
            [sys.executable, str(Path(raw.__file__)), str(self.path), str(self.path)],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("ambiguous", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_counter_epochs_against_enumerated_candidates(self):
        # Independent oracle: enumerate epochs instead of applying the parser's
        # modulo shortcut. Include exact bounds and a large timestamp origin.
        for lower in (0, 1, 32768, 65535, 65536, 100000, 2**32):
            for width in (0, 1, 32767, 32768, 65535, 65536, 131072):
                upper = lower + width
                for low in (0, 1, 1696, 32767, 32768, 65535):
                    candidates = [
                        low + epoch * 65536
                        for epoch in range(max(0, lower // 65536 - 1),
                                           upper // 65536 + 2)
                        if lower <= low + epoch * 65536 <= upper
                    ]
                    with self.subTest(lower=lower, upper=upper, low=low):
                        write_capture(self.path, [low], lower, upper)
                        if len(candidates) == 1:
                            capture = raw.read_capture(self.path)
                            self.assertEqual([key[1] for key in capture.events], candidates)
                        else:
                            with self.assertRaises(ValueError):
                                raw.read_capture(self.path)

    def test_shutters_are_half_open_and_tail_remains_visible(self):
        write_shutters(self.path, [(0, 10), (10, 20)], [0, 9, 10, 19, 20])
        capture = raw.read_capture(self.path)
        report = raw.compare(capture, raw.read_capture(self.path))
        self.assertEqual(report["left"]["pixel_events"], 5)
        self.assertEqual(report["left"]["selected_events"], 4)
        self.assertEqual(report["left"]["events_per_interval_per_stream"], {0: [2, 2]})
        self.assertEqual(report["left"]["excluded_events_per_stream"], {0: 1})

    def test_explicit_partial_stop_requires_opt_in(self):
        write_shutters(self.path, [(0, 10), (10, 20), (20, 25)], [1, 11, 21])
        left = raw.read_capture(self.path)
        write_shutters(self.path, [(0, 10), (10, 20)], [1, 11])
        right = raw.read_capture(self.path)
        with self.assertRaisesRegex(ValueError, "intervals differ"):
            raw.compare(left, right)
        report = raw.compare(left, right, frame_period=10)
        self.assertTrue(report["equivalent_within_selected_shutters"])
        self.assertEqual(report["selected_left_only"]["events"], 0)
        self.assertEqual(report["all_left_only"]["events"], 1)
        self.assertEqual(
            report["selection"]["left_excluded_final_partial_intervals_25ns_per_stream"],
            {0: [(20, 25)]},
        )
        self.assertEqual(report["original_left_intervals_25ns_per_stream"][0][-1], (20, 25))

    def test_partial_only_or_nonfinal_partial_intervals_are_rejected(self):
        for intervals in ([(0, 5)], [(0, 5), (5, 15)]):
            with self.subTest(intervals=intervals):
                write_shutters(self.path, intervals, [1])
                capture = raw.read_capture(self.path)
                with self.assertRaises(ValueError):
                    raw.compare(capture, capture, frame_period=10)

    def test_malformed_containers_are_rejected(self):
        write_capture(self.path, [1], 0, 20)
        valid = self.path.read_bytes()
        malformed = (
            b"", valid[:4], valid[:-1], b"BAD!" + valid[4:],
            valid[:4] + b"\x02" + valid[5:],  # unsupported stream
            valid[:5] + b"\x01" + valid[6:],  # reserved header byte
            valid[:6] + b"\x09\x00" + valid[8:],  # non-word payload size
        )
        for index, payload in enumerate(malformed):
            with self.subTest(case=index):
                self.path.write_bytes(payload)
                with self.assertRaises(ValueError):
                    raw.read_capture(self.path)

    def test_cli_json_and_all_three_exit_codes(self):
        import json

        right = self.path.with_name("right.tpx4")
        write_capture(self.path, [1, 1, 2], 0, 20)
        write_capture(right, [1, 1, 2], 0, 20)
        command = [sys.executable, str(Path(raw.__file__)), str(self.path), str(right)]
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0)
        report = json.loads(result.stdout)
        self.assertTrue(report["equivalent_within_selected_shutters"])
        self.assertEqual(report["left"]["sha256"], report["right"]["sha256"])
        self.assertIn("ambiguity rejected", report["coarse_timestamp_policy"])

        write_capture(right, [1, 2], 0, 20)
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["selected_left_only"]["events"], 1)

        right.write_bytes(b"TPX4")
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
