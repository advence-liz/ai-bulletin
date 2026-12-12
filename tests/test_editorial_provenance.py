"""Constructed RSS fixtures model fields observed in the saved arXiv snapshot."""

import json
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch

import daily_candidates as d
import editorial_triage as e
from source_audit import parse_feed

START, END = "2026-12-11", "2026-12-12"


def rss(entries):
    return ('<rss xmlns:arxiv="http://arxiv.org/schemas/atom"><channel>' + entries + '</channel></rss>').encode()


def entry(guid="oai:arXiv.org:2405.16640v3", kind="replace", url="https://arxiv.org/abs/2405.16640"):
    return (f'<item><title>Language model survey</title><link>{url}</link><guid>{guid}</guid>'
            f'<pubDate>Fri, 11 Dec 2026 00:00:00 -0500</pubDate>'
            f'<arxiv:announce_type>{kind}</arxiv:announce_type></item>')


def collect(data):
    return d.feed_result(parse_feed(data)[0], START, END, "announcement; not first submission")


def report(result):
    return {"schema_version": 1, "run_id": "fixture-run", "generated_at": "2026-12-11T06:00:00Z",
            "start": START, "end": END, "sources": {"arxiv-cs-ai": result}}


class ProvenanceTests(unittest.TestCase):
    def test_rss_announcement_types_survive_parser_and_candidate_export(self):
        for kind in ("new", "cross", "replace", "replace-cross"):
            with self.subTest(kind=kind):
                data = rss(entry(kind=kind))
                self.assertEqual(parse_feed(data)[0][0]["announce_type"], kind)
                row = collect(data)["items"][0]
                self.assertEqual(row["announce_type"], kind)
                self.assertEqual(row["source_id"], "oai:arXiv.org:2405.16640v3")
                self.assertEqual(row["work_id"], "2405.16640")
                self.assertEqual(row["version"], 3)
                self.assertEqual(row["version_id"], "2405.16640v3")
                self.assertEqual(row["published_raw"], "Fri, 11 Dec 2026 00:00:00 -0500")
                self.assertEqual(row["published"], "2026-12-11T05:00:00+00:00")
                self.assertEqual(row["date_basis"], "announcement; not first submission")
                self.assertNotIn("first_submitted", row)

    def test_multiple_versions_and_announcements_do_not_disappear_in_work_dedup(self):
        first = entry(guid="oai:arXiv.org:2405.16640v1", kind="new")
        revised = entry()
        cross = entry(kind="replace-cross")
        result = collect(rss(first + revised + cross + revised))
        self.assertEqual(len(result["items"]), 3)
        grouped = e.triage(report(result))["groups"]
        self.assertEqual(len(grouped), 1)
        self.assertEqual(len(grouped[0]["items"]), 3)
        self.assertEqual({row["version"] for row in grouped[0]["items"]}, {1, 3})
        self.assertFalse(grouped[0]["independent_corroboration"])

    def test_explicit_version_urls_survive_even_without_versioned_guid(self):
        entries = "".join(entry(guid="", url=f"https://arxiv.org/abs/2405.16640v{version}") for version in (1, 3))
        result = collect(rss(entries))
        self.assertEqual(len(result["items"]), 2)
        groups = e.triage(report(result))["groups"]
        self.assertEqual(len(groups), 1)
        self.assertEqual({row["version"] for row in groups[0]["items"]}, {1, 3})

    def test_legacy_versions_group_by_work_without_losing_records(self):
        entries = "".join(entry(guid=f"oai:arXiv.org:hep-th/9901001v{version}",
                                url=f"https://arxiv.org/abs/hep-th/9901001v{version}") for version in (1, 2))
        groups = e.triage(report(collect(rss(entries))))["groups"]
        self.assertEqual(len(groups), 1)
        self.assertEqual(len(groups[0]["items"]), 2)
        self.assertEqual(groups[0]["group_basis"], "paper_identity_not_version_change")

    def test_missing_version_is_unknown_not_assumed_v1(self):
        row = collect(rss(entry(guid="oai:arXiv.org:2405.16640", kind="cross")))["items"][0]
        self.assertEqual(row["work_id"], "2405.16640")
        self.assertIsNone(row["version"])
        self.assertIsNone(row["version_id"])

    def test_conflicting_guid_and_url_are_preserved_without_inventing_version(self):
        for url in ("https://arxiv.org/abs/2612.16984", "https://arxiv.org/abs/2405.16640v2"):
            with self.subTest(url=url):
                row = collect(rss(entry(url=url)))["items"][0]
                self.assertIsNone(row["version"])
                self.assertIsNone(row["version_id"])
                self.assertTrue(row["metadata_warnings"])
                self.assertEqual(row["source_id"], "oai:arXiv.org:2405.16640v3")

    def test_legacy_paper_version_can_be_identified_from_canonical_url(self):
        row = collect(rss(entry(guid="oai:arXiv.org:hep-th/9901001v2",
                                url="https://arxiv.org/abs/hep-th/9901001v2")))["items"][0]
        self.assertEqual(row["work_id"], "hep-th/9901001")
        self.assertEqual(row["version"], 2)

    def test_arxiv_looking_guid_on_another_host_is_not_arxiv_identity(self):
        row = collect(rss(entry(url="https://example.org/article")))["items"][0]
        self.assertNotIn("work_id", row)
        self.assertNotIn("version", row)

    def test_unknown_announcement_is_preserved_not_reclassified_as_new(self):
        row = collect(rss(entry(kind="future-kind")))["items"][0]
        self.assertEqual(row["announce_type"], "future-kind")
        self.assertTrue(row["metadata_warnings"])

    def test_triage_preserves_run_context_and_release_body_hash_without_body(self):
        row = {"id": "release:1", "url": "https://github.com/openai/codex/releases/tag/rust-v0.177.0",
               "title": "rust-v0.177.0", "published": "2026-12-11T05:00:00+00:00",
               "updated": "2026-12-11T06:00:00Z", "body_sha256": "a" * 64,
               "evidence_type": "source_metadata", "body": "must not export arbitrary source content"}
        data = report({"status": "ok", "items": [row]})
        data["sources"] = {"codex-releases": data["sources"]["arxiv-cs-ai"]}
        result = e.triage(data)
        self.assertEqual(result["candidate_run"]["run_id"], "fixture-run")
        self.assertEqual(result["candidate_run"]["generated_at"], data["generated_at"])
        record = result["groups"][0]["items"][0]
        self.assertEqual(record["body_sha256"], "a" * 64)
        self.assertEqual(record["updated"], row["updated"])
        self.assertEqual(record["evidence_type"], "source_metadata")
        self.assertNotIn("body", record)

    def test_empty_and_incomplete_sources_are_not_collection_ok(self):
        for sources in ({}, {"arxiv-cs-ai": {"status": "ok", "items": []}}):
            data = report({})
            data["sources"] = sources
            result = e.triage(data)
            self.assertFalse(result["collection_ok"])
            self.assertTrue(result["missing_sources"])

    def test_all_configured_successful_sources_can_be_collection_ok(self):
        data = report({})
        data["sources"] = {name: {"status": "ok", "items": []} for name in d.SOURCES}
        result = e.triage(data)
        self.assertTrue(result["collection_ok"])
        self.assertEqual(result["missing_sources"], [])
        self.assertFalse(result["publishable"])

    def test_human_queue_shows_version_and_announcement_without_claiming_novelty(self):
        result = e.triage(report(collect(rss(entry()))))
        rendered = e.render(result)
        self.assertIn("2405.16640v3", rendered)
        self.assertIn("replace", rendered)
        self.assertIn("公告", rendered)
        self.assertIn("实质增量未核", rendered)
        self.assertNotIn("首次提交：2026-12-11", rendered)

    def test_invalid_optional_metadata_is_rejected_before_rendering(self):
        base = collect(rss(entry()))
        for field, value in (("announce_type", ["replace"]), ("metadata_warnings", [None]),
                             ("metadata_warnings", "warning"), ("source_id", {}), ("version", True),
                             ("version", -1), ("updated", []), ("body_sha256", {})):
            with self.subTest(field=field, value=value):
                result = dict(base, items=[dict(base["items"][0], **{field: value})])
                with self.assertRaises(ValueError):
                    e.triage(report(result))

    def test_invalid_input_leaves_existing_cli_outputs_unchanged(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "candidates.json"
            output = root / "export"
            output.mkdir()
            history = root / "issues"
            history.mkdir()
            original = {"editorial-decisions.json": "old decisions", "editorial-shortlist.md": "old queue"}
            for name, content in original.items():
                (output / name).write_text(content)
            data = report(collect(rss(entry())))
            data["sources"]["arxiv-cs-ai"]["items"][0]["announce_type"] = ["replace"]
            source.write_text(json.dumps(data))
            with patch("sys.argv", ["editorial_triage.py", "--input", str(source),
                                    "--output", str(output), "--issues", str(history)]):
                with self.assertRaises(ValueError):
                    e.main()
            for name, content in original.items():
                self.assertEqual((output / name).read_text(), content)

    def test_request_provenance_reaches_queue_but_raw_file_path_does_not(self):
        class FakeFetcher:
            requests = []

            def __init__(self, *args, **kwargs):
                pass

            def get(self, url):
                data = b"[]" if "api.github.com" in url else rss(entry())
                return data, {"url": url, "final_url": url, "status": 200, "bytes": len(data),
                              "sha256": "b" * 64, "file": "private-local.response"}

        # This fixture exercises original RSS/REST provenance; the new dated
        # changelog formats have their own source_catalog regression fixtures.
        original_sources = {key: d.SOURCES[key] for key in
                            ('openai-news', 'simon-willison', 'arxiv-cs-ai', 'codex-releases')}
        with tempfile.TemporaryDirectory() as folder, patch.object(d, "Fetcher", FakeFetcher), \
                patch.object(d, 'SOURCES', original_sources):
            self.assertEqual(d.run(Namespace(start=START, end=END, output=folder, time_budget=30)), 0)
            data = json.loads((Path(folder) / "export/candidates.json").read_text())
            request = data["sources"]["arxiv-cs-ai"]["request"]
            self.assertEqual(request["sha256"], "b" * 64)
            self.assertNotIn("file", request)
            queue = e.triage(data)
            self.assertEqual(queue["source_status"]["arxiv-cs-ai"]["request"], request)


if __name__ == "__main__":
    unittest.main()
