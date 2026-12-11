import tempfile
import unittest
from pathlib import Path

import source_audit as s

ATOM = """<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>tag:x</id><title>v1</title><link href="https://github.com/x/y/releases/tag/v1"/><updated>2026-12-10T10:00:00Z</updated></entry></feed>"""


class AuditTests(unittest.TestCase):
    def test_feed_updated_is_not_publication(self):
        rows, meta = s.parse_feed(ATOM.encode())
        self.assertIsNone(rows[0]["published"])
        self.assertEqual(rows[0]["updated"], "2026-12-10T10:00:00Z")

    def test_non_feed_xml_is_rejected_instead_of_zero_entries(self):
        with self.assertRaises(ValueError):
            s.parse_feed(b"<html><body>upstream error</body></html>")

    def test_arxiv_versions_share_identity(self):
        self.assertEqual(s.identity("https://arxiv.org/abs/2612.00123v2"), "arxiv:2612.00123")
        self.assertEqual(s.identity("https://arxiv.org/abs/2612.00123v1"), "arxiv:2612.00123")

    def test_missing_now_is_not_missing_historically(self):
        result = s.compare({"a", "b"}, {"a"}, {"a", "b"}, {"a"}, complete=False)
        self.assertEqual(result["archive_not_current_feed"], ["b"])
        self.assertEqual(result["archive_never_seen"], [])
        self.assertEqual(result["seen_not_ingested"], ["b"])
        self.assertFalse(result["archive_complete"])
        self.assertNotIn("recall", result)

    def test_half_open_publication_window(self):
        self.assertTrue(s.in_window("2026-12-10T00:00:00Z", "2026-12-10", "2026-12-11"))
        self.assertFalse(s.in_window("2026-12-11T00:00:00Z", "2026-12-10", "2026-12-11"))

    def test_atomic_state_and_lock(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            with s.lock(root):
                with self.assertRaises(RuntimeError):
                    with s.lock(root):
                        pass
                s.save_json(root / "state.json", {"seen": ["a"]})
            with s.lock(root):
                self.assertEqual(s.load_json(root / "state.json", {})["seen"], ["a"])

    def test_unsafe_xml_is_rejected(self):
        with self.assertRaises(Exception):
            s.parse_feed(
                b'<!DOCTYPE a [<!ENTITY x "expanded">]><rss><channel><item><title>&x;</title></item></channel></rss>'
            )

    def test_github_numeric_repository_pagination(self):
        class Fake:
            def __init__(self):
                self.calls = 0

            def get(self, url):
                self.calls += 1
                if self.calls == 1:
                    return ATOM.encode(), {}
                if self.calls == 2:
                    import json

                    row = {
                        "id": 1,
                        "url": "https://api.github.com/repos/x/y/releases/1",
                        "draft": False,
                        "prerelease": False,
                        "html_url": "https://github.com/x/y/releases/tag/v1",
                        "tag_name": "v1",
                        "published_at": "2026-12-10T00:00:00Z",
                        "updated_at": "2026-12-10T10:00:00Z",
                    }
                    # Numeric repository identity is exposed via API's canonical URL.
                    row["url"] = "https://api.github.com/repositories/123/releases/1"
                    return json.dumps([row]).encode(), {
                        "link": '<https://api.github.com/repositories/123/releases?page=2>; rel="next"'
                    }
                return b"[]", {"link": ""}

        current, archive, meta = s.github(Fake(), "x/y", "2026-12-10", "2026-12-11", 3)
        self.assertTrue(meta["archive_complete"])
        self.assertEqual(len(archive), 1)

    def test_github_next_cannot_escape_allowlist(self):
        self.assertFalse(s.allowed("https://evil.test/next"))
        self.assertFalse(s.allowed("http://api.github.com/repos/a/b/releases"))
        self.assertTrue(s.allowed("https://api.github.com/repos/a/b/releases?page=2"))


if __name__ == "__main__":
    unittest.main()
