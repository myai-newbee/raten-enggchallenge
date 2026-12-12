import unittest


class ControlsProof(unittest.TestCase):
    def test_deliberate_failure_blocks_merge(self):
        # Intentional failure: proves CI blocks the merge. This branch is closed unmerged.
        self.assertEqual(1, 2)


if __name__ == "__main__":
    unittest.main()
