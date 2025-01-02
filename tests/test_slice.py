import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from slice import Sample, parse_line, parse_file, percentile, slice_by_scenario  # noqa: E402


class ParseTests(unittest.TestCase):
    def test_parses_elbencho_line(self):
        s = parse_line("elbencho xfs-nvme-1m throughput=1200MB/s iops=1200.0 lat=0.83ms")
        self.assertEqual(s.tool, "elbencho")
        self.assertEqual(s.throughput_mb_s, 1200.0)

    def test_parses_fio_line(self):
        s = parse_line("fio btrfs-4k throughput=980KB/s iops=240.0 lat=4.10ms")
        self.assertAlmostEqual(s.throughput_mb_s, 0.98)

    def test_rejects_noise(self):
        self.assertIsNone(parse_line("# header"))
        self.assertIsNone(parse_line("elbencho x throughput=fast"))


class StatsTests(unittest.TestCase):
    def test_percentile_is_nearest_rank(self):
        self.assertEqual(percentile([1, 2, 3, 4], 50), 2)
        self.assertEqual(percentile([1, 2, 3, 4], 100), 4)

    def test_percentile_rejects_empty(self):
        with self.assertRaises(ValueError):
            percentile([], 50)

    def test_slice_groups(self):
        s = [Sample("elbencho", "a", 100.0, 10, 1.0), Sample("elbencho", "a", 200.0, 20, 3.0)]
        out = slice_by_scenario(s)
        self.assertEqual(out["a"]["n"], 2)
        self.assertEqual(out["a"]["mean_throughput"], 150.0)
