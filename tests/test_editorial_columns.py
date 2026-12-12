import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import daily_candidates as d
import editorial_triage as e


def item(key, title, **metadata):
    return {'id': key, 'source_id': key, 'title': title, 'url': f'https://example.org/{key}',
            'published': '2026-12-11T01:00:00+00:00', **metadata}


def report(sources):
    return {'schema_version': 1, 'run_id': 'columns-fixture', 'generated_at': '2026-12-12T01:00:00Z',
            'start': '2026-12-10T16:00:00Z', 'end': '2026-12-11T16:00:00Z',
            'sources': {key: {'status': 'ok', 'items': values} for key, values in sources.items()}}


class EditorialColumnTests(unittest.TestCase):
    def test_other_known_source_cannot_lend_ai_eligibility_to_unrelated_research(self):
        paper = item('paper', 'A unrelated mathematical note')
        hardware = item('hardware', 'New AI glasses hardware')
        paper['url'] = hardware['url'] = 'https://arxiv.org/abs/2612.12345v1'
        result = e.triage(report({'arxiv-cs-ai': [paper], 'meta-news': [hardware]}))
        self.assertEqual(result['column_shortlists']['research'], [])
        self.assertEqual(len(result['column_shortlists']['hardware']), 1)

    def test_versioned_model_names_are_recognized_without_turning_desktop_into_a_model(self):
        result = e.triage(report({'aws-whats-new': [item('qwen-model', 'Qwen3.5 is now available on Amazon Bedrock')],
                                  'google-blog': [item('gemini-model', 'Introducing Gemini 4 Neon')]}))
        self.assertEqual(len(result['column_shortlists']['models_cn']), 1)
        self.assertEqual(len(result['column_shortlists']['models_global']), 1)
        self.assertEqual(len(result['column_shortlists']['coding_comparison']), 2)

    def test_actual_product_titles_do_not_masquerade_as_models_or_ai_hardware(self):
        data = report({
            'google-blog': [item('games', 'Dispatch, REPLACED, OKU, and more indie games launch on Googlebooks and more devices.'),
                            item('gemini-app', 'Hand off more to-dos with new connected apps in Gemini.')],
            'qwen-code-releases': [item('qwen-desktop', 'Qwen Code Desktop v0.29.9')],
        })
        result = e.triage(data)
        self.assertEqual(result['column_shortlists']['hardware'], [])
        self.assertEqual(result['column_shortlists']['models_cn'], [])
        self.assertEqual(result['column_shortlists']['models_global'], [])
        self.assertEqual(result['column_shortlists']['coding_comparison'], [])
        self.assertEqual(len(result['column_shortlists']['software']), 2)

    def test_requested_columns_have_independent_bounded_review_queues(self):
        data = report({
            'openai-news': [item('software', 'AI coding software desktop update'),
                            item('global', 'Introducing GPT model'),
                            item('compare', 'AI coding benchmark evaluation'),
                            item('money', 'AI subscription pricing for enterprise')],
            'nvidia-blog': [item('hardware', 'New Jetson AI robotics hardware')],
            'deepseek-updates': [item('cn', 'DeepSeek model update')],
            'salesforce-investor': [item('finance', 'Salesforce reports quarterly financial results')],
        })
        result = e.triage(data)
        for name in ('hardware', 'software', 'models_cn', 'models_global', 'coding_comparison',
                     'commercialization', 'finance'):
            self.assertTrue(result['column_shortlists'][name], name)
            self.assertLessEqual(len(result['column_shortlists'][name]), 2)
            self.assertFalse(result['column_status'][name]['publishable'])
        self.assertLessEqual(len(result['shortlist']), 6)
        self.assertFalse(result['publishable'])

    def test_unknown_or_previously_cited_sources_cannot_supply_column_eligibility(self):
        old = item('old', 'AI model')
        data = report({'openai-news': [old], 'unknown': [item('new', 'DeepSeek AI hardware financing benchmark')]})
        result = e.triage(data, published_urls={old['url']})
        self.assertTrue(all(not rows for rows in result['column_shortlists'].values()))

    def test_column_absence_and_failed_sources_are_visible_not_filler_news(self):
        data = report({'nvidia-blog': []})
        data['sources']['deepseek-updates'] = {'status': 'failed', 'error': 'fixture timeout'}
        result = e.triage(data)
        self.assertEqual(result['column_status']['hardware']['candidate_groups'], 0)
        self.assertIn('deepseek-updates', result['column_status']['models_cn']['failed_sources'])
        self.assertEqual(result['column_shortlists']['models_cn'], [])
        self.assertIn('没有合格候选', e.render_columns(result))
        self.assertNotIn('已发布', e.render_columns(result))

    def test_dated_records_on_one_changelog_page_do_not_merge_or_inherit_page_citation(self):
        rows = [item('a', 'DeepSeek model update', source_record='2026-12-11:model-a'),
                item('b', 'DeepSeek application API update', source_record='2026-12-11:api-b')]
        for row in rows:
            row['url'] = 'https://api-docs.deepseek.com/updates/'
        result = e.triage(report({'deepseek-updates': rows}), published_urls={rows[0]['url']})
        self.assertEqual(len(result['groups']), 2)
        self.assertTrue(result['column_shortlists']['models_cn'])
        self.assertTrue(all(g['group_basis'] == 'publisher_record_not_semantic_event' for g in result['groups']))

    def test_history_includes_approved_report_links(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            issues = root / 'issues'
            issues.mkdir()
            reports = root / 'reports' / '2026-12-12'
            reports.mkdir(parents=True)
            (reports / 'ai-products-models.md').write_text('[source](https://example.org/known)')
            self.assertIn('https://example.org/known', e.cited_urls(issues, root / 'reports'))


class CollectionColumnTests(unittest.TestCase):
    def test_calendar_date_is_explicit_reading_day_bucket_not_invented_publication_time(self):
        row = {'id': 'entry', 'source_id': 'entry', 'source_record': '2026-12-11:model',
               'title': 'DeepSeek model update', 'url': 'https://api-docs.deepseek.com/updates/',
               'published': '2026-12-11', 'published_raw': '2026-12-11', 'published_precision': 'day',
               'date_basis': 'publisher calendar date; timezone unknown', 'body_sha256': 'a' * 64}
        result = d.feed_result([row], '2026-12-10T16:00:00Z', '2026-12-11T16:00:00Z', 'snapshot')
        self.assertEqual(len(result['items']), 1)
        selected = result['items'][0]
        self.assertEqual(selected['published_precision'], 'day')
        self.assertEqual(selected['published_raw'], '2026-12-11')
        self.assertEqual(selected['source_record'], row['source_record'])
        self.assertIn('bucket', selected['date_basis'])
        self.assertIn('timezone unknown', selected['date_basis'])
        self.assertEqual(selected['published'], '2026-12-10T16:00:00+00:00')
        self.assertEqual(d.feed_result([row], '2026-12-11T16:00:00Z', '2026-12-12T16:00:00Z', 'snapshot')['items'], [])

    def test_each_source_has_separate_raw_directory_and_fair_wall_clock_slice(self):
        calls = []

        class Fetch:
            def __init__(self, root, deadline, **kwargs):
                self.root, self.deadline, self.requests = root, deadline, []
                calls.append((root, deadline))

            def get(self, url):
                return b'<rss><channel/></rss>', {'sha256': 'a' * 64, 'url': url}

        with tempfile.TemporaryDirectory() as folder, patch.object(d, 'Fetcher', Fetch), patch.object(d, 'SOURCES', {
                f'source-{n}': (f'https://example.org/{n}', 'publication') for n in range(6)}):
            args = SimpleNamespace(start='2026-12-11', end='2026-12-12', output=folder, time_budget=30)
            self.assertEqual(d.run(args), 0)
            self.assertEqual(len(calls), 6)
            self.assertEqual(len({root for root, _ in calls}), 6)
            self.assertLess(max(deadline for _, deadline in calls) - min(deadline for _, deadline in calls), 1)
            exported = json.loads((Path(folder) / 'export' / 'candidates.json').read_text())
            self.assertEqual(len(exported['sources']), 6)


if __name__ == '__main__':
    unittest.main()
