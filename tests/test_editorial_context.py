import unittest

import daily_candidates as d
import editorial_triage as e
from source_audit import parse_feed

DATE = '2026-12-11T05:00:00+00:00'


def candidate(title='A useful method', abstract=None, source='arxiv-cs-ai'):
    item = {'id': 'arxiv:2612.12345', 'title': title, 'url': 'https://arxiv.org/abs/2612.12345',
            'published': DATE, 'source': source}
    if abstract is not None:
        item.update(abstract=abstract, abstract_status='available')
    return item


def report(row):
    return {'schema_version': 1, 'run_id': 'fixture', 'generated_at': DATE,
            'start': '2026-12-11', 'end': '2026-12-12',
            'sources': {row['source']: {'status': 'ok', 'items': [row]}}}


class ContextQualityTests(unittest.TestCase):
    def test_arxiv_rss_abstract_survives_collection_and_triage(self):
        data = b'''<rss><channel><item><title>A useful method</title>
<link>https://arxiv.org/abs/2612.12345</link><guid>oai:arXiv.org:2612.12345v1</guid>
<pubDate>Fri, 11 Dec 2026 00:00:00 -0500</pubDate>
<description>arXiv:2612.12345v1 Announce Type: new
Abstract: We evaluate coding agents on a search benchmark.</description></item></channel></rss>'''
        rows = parse_feed(data)[0]
        self.assertEqual(rows[0]['abstract'], 'We evaluate coding agents on a search benchmark.')
        result = d.feed_result(rows, '2026-12-11', '2026-12-12', 'announcement; not first submission')
        row = result['items'][0]
        self.assertEqual(row['abstract_status'], 'available')
        q = report(dict(row, source='arxiv-cs-ai'))
        group = e.triage(q)['shortlist'][0]
        self.assertEqual(group['items'][0]['abstract'], row['abstract'])
        self.assertIn('摘要', ' '.join(group['reasons']))
        self.assertIn('摘要预览', e.render(e.triage(q)))
        self.assertFalse(group['publishable'])

    def test_abstract_qualifies_generic_research_title(self):
        row = candidate(abstract='We evaluate language models for robotic planning.')
        self.assertEqual(len(e.triage(report(row))['shortlist']), 1)

    def test_implicit_learning_topic_in_abstract_is_a_review_hint(self):
        row = candidate(abstract='A world model using reinforcement learning is evaluated on robotic tasks.')
        self.assertEqual(e.triage(report(row))['groups'][0]['category'], 'research')

    def test_unknown_or_other_sources_cannot_lend_abstract_eligibility(self):
        for source in ('unknown', 'openai-news', 'simon-willison'):
            row = candidate(abstract='We evaluate language models for coding.', source=source)
            self.assertEqual(e.triage(report(row))['shortlist'], [])

    def test_generic_language_model_topic_is_not_a_practical_workflow_bonus(self):
        row = candidate('Language model overview', 'We review language models.')
        self.assertEqual(e.triage(report(row))['groups'][0]['queue_priority'], 2)

    def test_explicit_coding_workflow_outweighs_generic_llm_benchmark_hint(self):
        generic = candidate('LLM benchmark', 'We evaluate language models.')
        coding = candidate('AI benchmark', 'We evaluate coding agents for software engineering.')
        self.assertGreater(e.triage(report(coding))['groups'][0]['queue_priority'],
                           e.triage(report(generic))['groups'][0]['queue_priority'])

    def test_measurement_hint_changes_reading_priority_not_truth(self):
        survey = candidate('Language model survey', 'We review language models.')
        benchmark = candidate('Language model evaluation', 'We evaluate coding agents on a search benchmark.')
        first, second = e.triage(report(survey)), e.triage(report(benchmark))
        self.assertGreater(second['groups'][0]['queue_priority'], first['groups'][0]['queue_priority'])
        self.assertFalse(second['groups'][0]['independent_corroboration'])
        self.assertNotIn('summary', second['groups'][0])

    def test_non_ai_abstract_is_not_eligible_and_old_citation_stays_update_check(self):
        row = candidate(abstract='We study chemical reactions in water.')
        self.assertEqual(e.triage(report(row))['shortlist'], [])
        row = candidate(abstract='We evaluate coding agents on a benchmark.')
        group = e.triage(report(row), {row['url']})['groups'][0]
        self.assertEqual(group['decision'], 'previously_cited_needs_update_check')

    def test_non_arxiv_descriptions_are_not_exported_as_abstracts(self):
        data = b'''<rss><channel><item><title>AI news</title><link>https://example.org/news</link>
<pubDate>Fri, 11 Dec 2026 00:00:00 -0500</pubDate><description>Private-looking full page body</description>
</item></channel></rss>'''
        rows = parse_feed(data)[0]
        result = d.feed_result(rows, '2026-12-11', '2026-12-12', 'publication')
        self.assertNotIn('abstract', result['items'][0])

    def test_arxiv_atom_summary_and_oversize_rss_are_bounded(self):
        data = b'''<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>http://arxiv.org/abs/2612.12345v1</id>
<title>A method</title><link href="https://arxiv.org/abs/2612.12345v1"/><published>2026-12-11T05:00:00Z</published>
<summary>We study language models.</summary></entry></feed>'''
        self.assertEqual(parse_feed(data)[0][0]['abstract'], 'We study language models.')
        data = ('<rss><channel><item><title>AI method</title><link>https://arxiv.org/abs/2612.12345</link>'
                '<pubDate>Fri, 11 Dec 2026 00:00:00 -0500</pubDate><description>'
                'arXiv:2612.12345v1 Announce Type: new Abstract: ' + 'x' * 12001 +
                '</description></item></channel></rss>').encode()
        result = d.feed_result(parse_feed(data)[0], '2026-12-11', '2026-12-12', 'announcement')
        self.assertNotIn('abstract', result['items'][0])
        self.assertEqual(result['items'][0]['abstract_status'], 'oversized')

    def test_available_abstract_must_be_present_and_nonempty(self):
        for value in (None, '', '   '):
            row = dict(candidate(), abstract=value, abstract_status='available')
            with self.assertRaises(ValueError):
                e.triage(report(row))
        row = dict(candidate(), abstract_status='available')
        with self.assertRaises(ValueError):
            e.triage(report(row))

    def test_invalid_or_excessive_abstract_metadata_is_rejected(self):
        for value in (['language models'], 'x' * 12001):
            with self.assertRaises(ValueError):
                e.triage(report(candidate(abstract=value)))


if __name__ == '__main__':
    unittest.main()
