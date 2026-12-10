"""Unit checks for deterministic mixed-traffic analysis helpers."""

import argparse
import json
from pathlib import Path
import sys
import tempfile
import unittest


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import mixed_traffic_checkpoint as checkpoint
from predictive_matrix import verify_run


class MixedTrafficAnalysis(unittest.TestCase):
    def test_nearest_rank_percentile(self):
        self.assertIsNone(checkpoint.percentile_nearest_rank([], 0.95))
        self.assertEqual(1, checkpoint.percentile_nearest_rank([1], 0.95))
        self.assertEqual(5, checkpoint.percentile_nearest_rank([1, 2, 3, 4, 5], 0.95))
        self.assertEqual(2, checkpoint.percentile_nearest_rank([4, 1, 3, 2], 0.50))

    def test_jain_fairness(self):
        self.assertIsNone(checkpoint.jain([]))
        self.assertIsNone(checkpoint.jain([0, 0]))
        self.assertAlmostEqual(1.0, checkpoint.jain([4, 4, 4, 4]))
        self.assertAlmostEqual(0.5, checkpoint.jain([1, 0]))

    def test_allocation_batches_are_order_independent_within_ppdu(self):
        rows = [
            {"decision_id": "1", "aid": "2", "ru_type": "52-tones", "ru_index": "2", "mcs": "5", "nss": "1"},
            {"decision_id": "1", "aid": "1", "ru_type": "52-tones", "ru_index": "1", "mcs": "5", "nss": "1"},
            {"decision_id": "2", "aid": "3", "ru_type": "242-tones", "ru_index": "1", "mcs": "5", "nss": "1"},
        ]
        batches = checkpoint.allocation_batches(rows, "decision_id")
        self.assertEqual("1", batches[0][0][0])
        self.assertEqual("2", batches[0][1][0])
        self.assertEqual(1, len(batches[1]))


class MatrixReuse(unittest.TestCase):
    def test_requires_exact_passed_configuration_source_and_raw_traces(self):
        label, policy = "be12-run2-rap-batch", "rap-batch"
        configuration = checkpoint.experiment_configuration(argparse.Namespace(
            be_rate="12Mbps", duration="5s", drain_time="200ms", seed=1, rng_run=2,
            deadline_ms=10.0, be_target_ratio=0.9, conditional_history=False,
        ))
        source = {"ns3_diff_sha256": "patch-state"}
        with tempfile.TemporaryDirectory() as temp:
            raw = Path(temp) / label
            raw.mkdir()
            (raw / "validation.json").write_text('{"status": "PASSED"}', encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "missing run-metadata"):
                verify_run(raw, label, policy, configuration, source)
            checksums = {}
            for name in checkpoint.PREDICTIVE_RAW_FILES:
                path = raw / name
                path.write_text("fixture", encoding="utf-8")
                checksums[name] = checkpoint.sha256(path)
            metadata = {
                "schema": checkpoint.RUN_SCHEMA, "run_id": label, "scheduler": policy,
                "status": "PASSED", "returncode": 0,
                "configuration": configuration, "source": source, "checksums": checksums,
            }
            (raw / "run-metadata.json").write_text(json.dumps(metadata), encoding="utf-8")
            verified = verify_run(raw, label, policy, configuration, source)
            self.assertEqual(set(checksums) | {"run-metadata.json"}, set(verified))
            for change in ({"duration": "1s"}, {"ll_deadline_ms": 5.0},
                           {"conditional_history": True}, {"be_target_ratio": 0.8}):
                with self.subTest(change=change), self.assertRaisesRegex(RuntimeError, "configuration"):
                    verify_run(raw, label, policy, configuration | change, source)
            with self.assertRaisesRegex(RuntimeError, "source"):
                verify_run(raw, label, policy, configuration, {"ns3_diff_sha256": "old"})
            path = raw / "packet-events.csv"
            path.write_text("modified", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "modified raw trace"):
                verify_run(raw, label, policy, configuration, source)
            path.unlink()
            with self.assertRaisesRegex(RuntimeError, "missing raw trace"):
                verify_run(raw, label, policy, configuration, source)


if __name__ == "__main__":
    unittest.main()
