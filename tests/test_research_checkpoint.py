import tempfile
import unittest
from pathlib import Path
from RnD.research_checkpoint import load_checkpoint, save_checkpoint

class CheckpointTests(unittest.TestCase):
    def test_resume(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "checkpoint.json"
            cfg = {"asset": "BTCUSDT", "sizes": [1, 2]}
            self.assertEqual(load_checkpoint(p, cfg)["next_index"], 0)
            save_checkpoint(p, cfg, 42)
            self.assertEqual(load_checkpoint(p, cfg)["next_index"], 42)
            with self.assertRaises(ValueError):
                load_checkpoint(p, {"asset": "ETHUSDT"})
            with self.assertRaises(ValueError):
                save_checkpoint(p, cfg, -1)

if __name__ == "__main__":
    unittest.main()
