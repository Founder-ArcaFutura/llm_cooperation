import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import armd_config as config


class ArmDScheduleTests(unittest.TestCase):
    def test_full_horizon_and_optimizer_updates_match_arm_b(self):
        self.assertEqual(config.PLANNED_SCHEDULE_TOKENS, 28_417_632)
        self.assertEqual(config.total_optimizer_updates(), 13_883)
        self.assertEqual(config.expected_updates_by_checkpoint()[13], 13_883)

    def test_early_boundaries_and_learning_rates_match_recorded_arm_b(self):
        updates = config.expected_updates_by_checkpoint()
        for marker, (tokens, expected_update, expected_lr) in enumerate(
                config.ARM_B_EARLY_SCHEDULE_REFERENCE, start=1):
            self.assertEqual(config.FULL_ARM_B_CHECKPOINTS[marker - 1][0], tokens)
            self.assertEqual(updates[marker], expected_update)
            self.assertTrue(math.isclose(config.learning_rate_after_update(expected_update),
                                         expected_lr, rel_tol=1e-12, abs_tol=1e-15))

    def test_initial_stop_is_exact_two_matched_passes_with_full_schedule_retained(self):
        self.assertEqual(config.INITIAL_STOP_TOKENS, 1_776_102)
        self.assertEqual(config.EARLY_CHECKPOINTS[-1][0], config.INITIAL_STOP_TOKENS)
        self.assertGreater(config.PLANNED_SCHEDULE_TOKENS, config.INITIAL_STOP_TOKENS)


if __name__ == "__main__":
    unittest.main()
