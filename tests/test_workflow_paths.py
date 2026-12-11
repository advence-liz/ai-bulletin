import unittest
from pathlib import Path


class WorkflowPaths(unittest.TestCase):
    def test_daily_pipeline_uses_one_private_output_root(self):
        content = (Path(__file__).resolve().parents[1] / '.github/workflows/daily-candidates.yml').read_text()
        self.assertNotIn('$RUNNER_TEMP/daily-candidates', content)
        self.assertIn('--input .audit-data/daily-candidates/export/candidates.json', content)
        self.assertIn('--input .audit-data/daily-candidates/export/editorial-decisions.json', content)
        self.assertIn('--input .audit-data/daily-candidates/export/evidence-pack.json', content)
        self.assertIn('path: .audit-data/daily-candidates/export/', content)


if __name__ == '__main__':
    unittest.main()
