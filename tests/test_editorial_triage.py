import tempfile
import unittest
from pathlib import Path

import editorial_triage as e


def item(key, title, url=None):
    return {"id": key, "title": title, "url": url or f"https://example.org/{key}",
            "published": "2026-12-11T01:00:00+00:00"}


def report(sources):
    return {"schema_version": 1, "start": "2026-12-10T00:00:00Z", "end": "2026-12-11T12:00:00Z",
            "sources": {key: {"status": "ok", "archive_complete": False, "items": values}
                        for key, values in sources.items()}}


class TriageTests(unittest.TestCase):
    def test_official_publisher_does_not_make_every_story_ai_relevant(self):
        result = e.triage(report({"openai-news": [item("housing", "Investing in San Francisco")]}))
        self.assertEqual(result["shortlist"], [])
        self.assertEqual(result["groups"][0]["decision"], "needs_context")

    def test_title_matching_is_a_queue_hint_not_value_or_truth(self):
        result = e.triage(report({"openai-news": [item("model", "Introducing a new language model")]}))
        self.assertEqual(len(result["shortlist"]), 1)
        group = result["shortlist"][0]
        self.assertEqual(group["decision"], "needs_original_review")
        self.assertFalse(group["publishable"])
        self.assertIn("标题", " ".join(group["reasons"]))
        self.assertNotIn("summary", group)

    def test_patch_number_alone_does_not_establish_news_value(self):
        result = e.triage(report({"codex-releases": [item("patch", "rust-v0.176.1")]}))
        self.assertEqual(result["shortlist"], [])
        self.assertEqual(result["groups"][0]["decision"], "needs_context")

    def test_codex_patch_and_base_are_one_version_family_not_same_claim(self):
        rows = [item("base", "rust-v0.177.0"), item("patch", "rust-v0.177.1")]
        result = e.triage(report({"codex-releases": rows}))
        self.assertEqual(len(result["groups"]), 1)
        self.assertEqual(len(result["groups"][0]["items"]), 2)
        self.assertEqual(result["groups"][0]["group_basis"], "version_family_not_semantic_event")

    def test_papers_normalize_versioned_canonical_links(self):
        rows = [item("v1", "Language model inference", "https://arxiv.org/abs/2612.12345v1"),
                item("v2", "Language model inference", "https://arxiv.org/abs/2612.12345v2")]
        result = e.triage(report({"arxiv-cs-ai": rows}))
        self.assertEqual(len(result["groups"]), 1)
        self.assertEqual(len(result["groups"][0]["items"]), 2)

    def test_identical_titles_with_distinct_urls_are_not_merged(self):
        result = e.triage(report({"openai-news": [item("a", "AI model"), item("b", "AI model")]}))
        self.assertEqual(len(result["groups"]), 2)

    def test_duplicate_url_across_sources_is_one_material_not_independence(self):
        shared = item("a", "AI model", "https://example.org/same")
        result = e.triage(report({"openai-news": [shared], "simon-willison": [dict(shared, id="b")]}))
        self.assertEqual(len(result["groups"]), 1)
        self.assertFalse(result["groups"][0]["independent_corroboration"])

    def test_research_and_coding_do_not_fill_the_whole_shortlist(self):
        papers = [item(str(n), f"Language model inference benchmark {n}") for n in range(8)]
        releases = [item(f"c{n}", f"rust-v0.{n}.0") for n in range(3)]
        result = e.triage(report({"arxiv-cs-ai": papers, "codex-releases": releases}))
        self.assertLessEqual(sum(g["category"] == "research" for g in result["shortlist"]), 2)
        self.assertLessEqual(sum(g["category"] == "coding" for g in result["shortlist"]), 1)
        self.assertEqual(len(result["groups"]), 11)

    def test_failed_source_is_visible_and_never_zero_coverage(self):
        data = report({})
        data["sources"]["openai-news"] = {"status": "failed", "error": "HTTP 429"}
        result = e.triage(data)
        self.assertEqual(result["source_status"]["openai-news"]["status"], "failed")
        self.assertFalse(result["collection_ok"])
        self.assertFalse(result["publishable"])

    def test_input_order_does_not_change_group_ids_or_priority(self):
        rows = [item("z", "AI model"), item("a", "AI model")]
        first = e.triage(report({"openai-news": rows}))
        second = e.triage(report({"openai-news": list(reversed(rows))}))
        self.assertEqual([g["id"] for g in first["shortlist"]], [g["id"] for g in second["shortlist"]])

    def test_unknown_source_is_retained_but_cannot_be_shortlisted(self):
        result = e.triage(report({"unknown": [item("x", "AI breakthrough")]}))
        self.assertEqual(result["shortlist"], [])
        self.assertEqual(result["groups"][0]["decision"], "needs_context")

    def test_source_snapshot_is_not_complete_archive_after_triage(self):
        result = e.triage(report({"openai-news": [item("a", "AI model")]}))
        self.assertFalse(result["source_status"]["openai-news"]["archive_complete"])
        self.assertIn("不是日报", e.render(result))

    def test_empty_input_does_not_fabricate_fallback_stories(self):
        result = e.triage(report({"openai-news": []}))
        self.assertEqual(result["shortlist"], [])
        self.assertEqual(result["groups"], [])
        self.assertFalse(result["publishable"])

    def test_previously_cited_material_is_retained_for_update_check_not_new_story(self):
        row = item("old", "AI model", "https://example.org/old")
        result = e.triage(report({"openai-news": [row]}), published_urls={row["url"]})
        self.assertEqual(result["shortlist"], [])
        self.assertEqual(result["groups"][0]["decision"], "previously_cited_needs_update_check")
        self.assertFalse(result["groups"][0]["publishable"])

    def test_uncited_version_remains_reviewable_even_when_same_paper_was_cited(self):
        rows = [item("v1", "Language model inference", "https://arxiv.org/abs/2612.12345v1"),
                item("v2", "Language model inference", "https://arxiv.org/abs/2612.12345v2")]
        result = e.triage(report({"arxiv-cs-ai": rows}), published_urls={rows[0]["url"]})
        self.assertEqual(len(result["shortlist"]), 1)
        self.assertEqual(sum(row["previously_cited"] for row in result["groups"][0]["items"]), 1)

    def test_old_base_cannot_qualify_an_uncited_patch(self):
        rows = [item("base", "rust-v0.177.0", "https://github.com/openai/codex/releases/tag/rust-v0.177.0"),
                item("patch", "rust-v0.177.2", "https://github.com/openai/codex/releases/tag/rust-v0.177.2")]
        result = e.triage(report({"codex-releases": rows}), published_urls={rows[0]["url"]})
        self.assertEqual(result["shortlist"], [])
        self.assertEqual(result["groups"][0]["decision"], "needs_context")
        self.assertEqual(len(result["groups"][0]["items"]), 2)

    def test_same_codex_url_in_commentary_is_not_a_second_group(self):
        url = "https://github.com/openai/codex/releases/tag/rust-v0.177.0"
        result = e.triage(report({"codex-releases": [item("release", "rust-v0.177.0", url)],
                                  "simon-willison": [item("comment", "Codex AI coding update", url)]}))
        self.assertEqual(len(result["groups"]), 1)
        self.assertEqual(len(result["shortlist"]), 1)
        self.assertEqual(len(result["groups"][0]["items"]), 2)

    def test_history_inline_links_accept_optional_titles_and_angle_destinations(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "2026-12-10.md").write_text(
                '[原文](https://example.org/old "来源")\n'
                "[单引号](https://example.org/single '来源')\n"
                '[括号](https://example.org/parens (来源))\n'
                '[尖括号](<https://example.org/angle> "来源")\n', encoding="utf-8")
            urls = e.cited_urls(root)
            self.assertEqual(urls, {"https://example.org/old", "https://example.org/single",
                                    "https://example.org/parens", "https://example.org/angle"})
            result = e.triage(report({"openai-news": [item("old", "AI model", "https://example.org/old")]}),
                              published_urls=urls)
            self.assertEqual(result["groups"][0]["decision"], "previously_cited_needs_update_check")

    def test_old_paper_title_cannot_supply_keywords_for_a_new_version(self):
        rows = [item("v1", "AI language model", "https://arxiv.org/abs/2612.12345v1"),
                item("v2", "A new benchmark", "https://arxiv.org/abs/2612.12345v2")]
        result = e.triage(report({"arxiv-cs-ai": rows}), published_urls={rows[0]["url"]})
        self.assertEqual(result["shortlist"], [])
        self.assertEqual(result["groups"][0]["decision"], "needs_context")

    def test_old_known_source_cannot_qualify_a_new_unknown_source(self):
        old = item("v1", "AI language model", "https://arxiv.org/abs/2612.12345v1")
        new = item("v2", "AI language model", "https://arxiv.org/abs/2612.12345v2")
        result = e.triage(report({"arxiv-cs-ai": [old], "unknown": [new]}), published_urls={old["url"]})
        self.assertEqual(result["shortlist"], [])
        self.assertEqual(result["groups"][0]["decision"], "needs_context")

    def test_same_url_relation_is_transitive_across_version_family(self):
        base = item("base", "rust-v0.177.0", "https://github.com/openai/codex/releases/tag/rust-v0.177.0")
        patch = item("patch", "rust-v0.177.1", "https://github.com/openai/codex/releases/tag/rust-v0.177.1")
        commentary = item("comment", "AI coding update", patch["url"])
        result = e.triage(report({"codex-releases": [base, patch], "simon-willison": [commentary]}))
        self.assertEqual(len(result["groups"]), 1)
        self.assertEqual(len(result["groups"][0]["items"]), 3)
        self.assertEqual(result["groups"][0]["group_basis"], "version_family_not_semantic_event")

    def test_other_source_title_cannot_make_a_codex_patch_a_base_release(self):
        url = "https://github.com/openai/codex/releases/tag/rust-v0.177.1"
        result = e.triage(report({"codex-releases": [item("patch", "rust-v0.177.1", url)],
                                  "simon-willison": [item("quote", "rust-v0.177.0", url)]}))
        self.assertEqual(result["shortlist"], [])
        self.assertEqual(result["groups"][0]["decision"], "needs_context")

    def test_unknown_source_title_cannot_supply_research_keywords(self):
        url = "https://arxiv.org/abs/2612.12345v1"
        result = e.triage(report({"arxiv-cs-ai": [item("paper", "A new benchmark", url)],
                                  "unknown": [item("spoof", "AI language model", url)]}))
        self.assertEqual(result["shortlist"], [])
        self.assertEqual(result["groups"][0]["decision"], "needs_context")

    def test_parentheses_in_inline_url_are_preserved_in_history(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            url = "https://example.org/AI_(research)"
            (root / "2026-12-10.md").write_text(f"[原文]({url})", encoding="utf-8")
            urls = e.cited_urls(root)
            self.assertEqual(urls, {url})
            result = e.triage(report({"openai-news": [item("old", "AI model", url)]}), published_urls=urls)
            self.assertEqual(result["groups"][0]["decision"], "previously_cited_needs_update_check")

    def test_unknown_titles_cannot_qualify_official_news_or_commentary(self):
        url = "https://example.org/shared"
        for source in ("openai-news", "simon-willison"):
            with self.subTest(source=source):
                result = e.triage(report({source: [item("original", "A local event", url)],
                                          "unknown": [item("spoof", "AI language model", url)]}))
                self.assertEqual(result["shortlist"], [])
                self.assertEqual(result["groups"][0]["decision"], "needs_context")

    def test_unknown_title_cannot_add_research_priority_bonus(self):
        url = "https://arxiv.org/abs/2612.12345v1"
        result = e.triage(report({"arxiv-cs-ai": [item("paper", "AI agents", url)],
                                  "unknown": [item("spoof", "Language model inference", url)]}))
        self.assertEqual(result["groups"][0]["queue_priority"], 2)

    def test_history_parser_handles_nested_escaped_and_reference_links_not_code(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "2026-12-10.md").write_text(
                '[nested](https://example.org/AI_(a_(b)) "caption")\n'
                r'[escaped](https://example.org/AI_\(research\))' + '\n'
                '[reference][original]\n\n[original]: https://example.org/ref "caption"\n\n'
                '`[not a citation](https://example.org/code)`\n', encoding="utf-8")
            self.assertEqual(e.cited_urls(root), {"https://example.org/AI_(a_(b))",
                                                  "https://example.org/AI_(research)", "https://example.org/ref"})


if __name__ == "__main__":
    unittest.main()
