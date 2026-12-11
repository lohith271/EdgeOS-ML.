"""Regression tests for QEMU measurement parsing and assignment arithmetic."""
import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from benchmark_qemu import image_reduction
from guest_measurements import parse_system, records


class QemuMeasurements(unittest.TestCase):
    def test_image_reduction_at_target(self):
        self.assertEqual(image_reduction(60, 100), 40)
        self.assertEqual(image_reduction(125, 100), -25)

    def test_reject_unmeasured_sizes(self):
        with self.assertRaises(ValueError):
            image_reduction(10, 0)
        with self.assertRaises(ValueError):
            image_reduction(0, 10)

    def test_serial_records_require_output_line(self):
        text = 'echo EDGEOS_MODEL {"uid": 0}\r\nEDGEOS_MODEL {"uid": 1000}\r\n'
        self.assertEqual(records(text, "MODEL"), [{"uid": 1000}])
        self.assertEqual(parse_system("EDGEOS_SYSTEM idle_ram_kib 1234\r\n"), {"idle_ram_kib": 1234})


if __name__ == "__main__":
    unittest.main()
