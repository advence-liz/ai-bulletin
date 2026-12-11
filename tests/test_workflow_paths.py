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
    def test_persistent_recovery_is_main_only_and_facts_default_to_zero_extra_calls(self):
        content = (Path(__file__).resolve().parents[1] / '.github/workflows/daily-candidates.yml').read_text()
        self.assertIn('python collection_recovery.py', content)
        self.assertIn("steps.scan.outputs.has_work == 'true'", content)
        self.assertIn("github.ref == 'refs/heads/main'", content)
        self.assertIn('git add -- state/collection.json', content)
        self.assertNotIn('--force', content)
        self.assertIn('npm run review:facts', content)
        self.assertIn('--mode rules', content)

    def test_state_only_advances_after_successful_export_retention(self):
        content = (Path(__file__).resolve().parents[1] / '.github/workflows/daily-candidates.yml').read_text()
        self.assertLess(content.index('uses: actions/upload-artifact@v4'), content.index('Persist only validated public observation state'))
        self.assertIn("steps.exports.outcome == 'success'", content)

    def test_both_ci_and_pages_explicitly_check_publication_before_build(self):
        root = Path(__file__).resolve().parents[1]
        for filename in ('verify.yml', 'pages.yml'):
            content = (root / '.github/workflows' / filename).read_text()
            self.assertIn('npm run check:publication', content)
            self.assertLess(content.index('npm run check:publication'), content.index('npm run build'))


if __name__ == '__main__':
    unittest.main()
