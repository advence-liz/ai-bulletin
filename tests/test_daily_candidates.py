import tempfile
import unittest
from pathlib import Path

import daily_candidates as d


class CandidateTests(unittest.TestCase):
    def test_rss_dates_normalize_and_window_is_half_open(self):
        self.assertEqual(d.timestamp("Fri, 11 Dec 2026 00:00:00 -0500"), "2026-12-11T05:00:00+00:00")
        self.assertTrue(d.selected("2026-12-11T00:00:00Z", "2026-12-11", "2026-12-12"))
        self.assertFalse(d.selected("2026-12-12T00:00:00Z", "2026-12-11", "2026-12-12"))

    def test_missing_publication_is_not_replaced_by_update(self):
        row = {"id": "a", "url": "https://example.org/a", "title": "a", "published": None,
               "updated": "2026-12-11T00:00:00Z"}
        result = d.feed_result([row], "2026-12-11", "2026-12-12", "publication")
        self.assertEqual(result["items"], [])
        self.assertEqual(result["unknown_date"], 1)
        self.assertFalse(result["archive_complete"])

    def test_feed_ids_deduplicate_and_unsafe_links_are_excluded(self):
        row = {"id": "a", "url": "https://example.org/a", "title": "a", "published": "2026-12-11T00:00:00Z"}
        result = d.feed_result([row, row, dict(row, id="bad", url="javascript:alert(1)")],
                               "2026-12-11", "2026-12-12", "publication")
        self.assertEqual(len(result["items"]), 1)
        self.assertEqual(result["unsafe_link"], 1)

    def test_github_snapshot_excludes_drafts_and_prereleases(self):
        row = {"id": 1, "html_url": "https://github.com/openai/codex/releases/tag/v1", "tag_name": "v1",
               "draft": False, "prerelease": False, "published_at": "2026-12-11T01:00:00Z", "body": "public text"}
        result = d.release_result([row, dict(row, id=2, prerelease=True), dict(row, id=3, draft=True)],
                                  "2026-12-11", "2026-12-12")
        self.assertEqual(len(result["items"]), 1)
        self.assertNotIn("body", result["items"][0])
        self.assertFalse(result["archive_complete"])

    def test_source_errors_are_not_zero_news(self):
        report = {"start": "2026-12-11", "end": "2026-12-12", "sources": {"bad": {"status": "failed", "error": "HTTP 429"}}}
        self.assertIn("failed", d.render(report))
        self.assertNotIn("候选：0", d.render(report))

    def test_source_allowlist_and_redirects_reject_other_hosts(self):
        self.assertTrue(d.allowed("https://openai.com/news/rss.xml"))
        self.assertFalse(d.allowed("https://evil.test/feed"))
        self.assertFalse(d.allowed("https://openai.com:444/news/rss.xml"))
        self.assertFalse(d.allowed("https://user@openai.com/news/rss.xml"))

    def test_markdown_titles_cannot_inject_extra_sections(self):
        report = {"start": "2026-12-11", "end": "2026-12-12", "sources": {"ok": {
            "status": "ok", "date_basis": "publication", "unknown_date": 0, "unsafe_link": 0,
            "items": [{"title": "safe\n## injected [link]", "url": "https://example.org/a", "published": "2026-12-11"}]}}}
        self.assertNotIn("\n## injected", d.render(report))

    def test_exports_contain_no_raw_response_or_body(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            d.export(root, {"start": "2026-12-11", "end": "2026-12-12", "sources": {}})
            self.assertEqual({p.name for p in root.iterdir()}, {"candidates.json", "candidates.md"})

    def test_links_with_control_characters_are_rejected(self):
        self.assertFalse(d.safe_link("https://example.org/a\n## injected"))

    def test_failed_run_exports_all_source_failures_and_exits_nonzero(self):
        from argparse import Namespace
        from unittest.mock import patch

        class FailedFetcher:
            requests = []

            def __init__(self, *args, **kwargs):
                pass

            def get(self, url):
                raise TimeoutError("fixture timeout")

        with tempfile.TemporaryDirectory() as folder, patch.object(d, "Fetcher", FailedFetcher):
            args = Namespace(start="2026-12-11", end="2026-12-12", output=folder, time_budget=30)
            self.assertEqual(d.run(args), 1)
            import json

            report = json.loads((Path(folder) / "export" / "candidates.json").read_text())
            self.assertEqual(len(report["sources"]), len(d.SOURCES))
            self.assertTrue(all(result["status"] == "failed" for result in report["sources"].values()))


if __name__ == "__main__":
    unittest.main()
