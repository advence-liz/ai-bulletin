import unittest
from pathlib import Path


class PagesWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.content = (Path(__file__).resolve().parents[1] / '.github/workflows/pages.yml').read_text()

    def test_upload_and_deploy_select_the_same_run_attempt_artifact(self):
        self.assertIn('PAGES_ARTIFACT: github-pages-${{ github.run_id }}-${{ github.run_attempt }}', self.content)
        self.assertIn('name: ${{ env.PAGES_ARTIFACT }}', self.content)
        self.assertIn('artifact_name: ${{ env.PAGES_ARTIFACT }}', self.content)

    def test_artifact_admission_has_read_permission_deadline_and_exact_match(self):
        self.assertIn('actions: read', self.content)
        self.assertIn('timeout-minutes: 2', self.content)
        self.assertIn('timeout 10s gh api', self.content)
        self.assertIn('seq 1 12', self.content)
        self.assertIn('and .expired == false', self.content)
        self.assertIn('1) exit 0', self.content)
        self.assertIn('exit 1', self.content)


if __name__ == '__main__':
    unittest.main()
