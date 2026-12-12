import hashlib
import json
import unittest

import source_catalog as s

RSS = b'''<rss><channel><item><guid>release-1</guid><title>Official update</title>
<link>https://blog.google/update/</link><pubDate>Fri, 11 Dec 2026 17:00:00 GMT</pubDate>
<description>PRIVATE BODY</description></item></channel></rss>'''
MD = '# Change Log\n\n## Date: 2026-12-11\n\n### New model\n\nPRIVATE A\n\n## Date: 2026-12-10\n\n### Other model\n\nPRIVATE B\n'
CARD = '<div><div><span>1.2.0</span><span>Released Dec 11, 2026</span></div><div><h2>Release v1.2.0</h2><article><h2>New Features</h2><p>PRIVATE BODY</p></article></div></div>'


def release(**overrides):
    row = {'id': 12, 'name': 'Release v1', 'tag_name': 'v1', 'draft': False, 'prerelease': False,
           'html_url': 'https://github.com/QwenLM/qwen-code/releases/tag/v1',
           'published_at': '2026-12-11T12:00:00Z', 'body': 'PRIVATE BODY'}
    return row | overrides


class CatalogTests(unittest.TestCase):
    def test_catalog_column_contract(self):
        self.assertEqual(set(s.EXTRA_SOURCES), set(s.SOURCE_COLUMNS))
        allowed = {'hardware', 'software', 'models_cn', 'models_global', 'coding_comparison',
                   'commercialization', 'finance', 'industry', 'research', 'commentary'}
        for value in s.SOURCE_COLUMNS.values():
            self.assertIsInstance(value, tuple)
            self.assertTrue(value)
            self.assertLessEqual(set(value), allowed)

    def test_feed_metadata_only(self):
        row = s.parse_extra('google-blog', RSS)[0]
        self.assertEqual(row['source_id'], 'release-1')
        self.assertEqual(row['published'], 'Fri, 11 Dec 2026 17:00:00 GMT')
        self.assertNotIn('PRIVATE', json.dumps(row))

    def test_feed_missing_dates_remain_unknown(self):
        row = s.parse_extra('google-blog', RSS.replace(b'<pubDate>Fri, 11 Dec 2026 17:00:00 GMT</pubDate>', b''))[0]
        self.assertIsNone(row['published'])
        self.assertIn('missing_publication_date', row['metadata_warnings'])

    def test_empty_valid_feed_is_quiet_snapshot(self):
        for data in (b'<rss><channel/></rss>', b'<feed xmlns="http://www.w3.org/2005/Atom"/>'):
            self.assertEqual(s.parse_extra('google-blog', data), [])

    def test_feed_fails_closed_on_invalid_identity_or_structure(self):
        for data in (b'<html/>', RSS.replace(b'Official update', b''),
                     RSS.replace(b'https://blog.google/update/', b'javascript:alert(1)')):
            with self.subTest(data=data), self.assertRaises(ValueError):
                s.parse_extra('google-blog', data)

    def test_xml_entities_rejected(self):
        with self.assertRaises(ValueError):
            s.parse_extra('google-blog', b'<!DOCTYPE rss>' + RSS)

    def test_deepseek_dates_sections_and_no_invented_anchor(self):
        rows = s.parse_extra('deepseek-updates', MD.encode())
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]['published'], '2026-12-11')
        self.assertEqual(rows[0]['published_raw'], '2026-12-11')
        self.assertEqual(rows[0]['published_precision'], 'day')
        self.assertEqual(rows[0]['date_basis'], 'publisher calendar date; timezone unknown')
        self.assertNotEqual(rows[0]['source_record'], rows[1]['source_record'])
        self.assertEqual(rows[0]['body_sha256'], hashlib.sha256(MD[MD.index('## Date:'):MD.index('## Date: 2026-12-10')].encode()).hexdigest())
        self.assertNotIn('#', rows[0]['url'])
        self.assertNotIn('PRIVATE', json.dumps(rows))
        self.assertIn('New model', rows[0]['title'])

    def test_markdown_fenced_fake_dates_not_records(self):
        rows = s.parse_extra('deepseek-updates', (MD + '\n```\n## Date: 2026-12-09\n```\n').encode())
        self.assertEqual(len(rows), 2)

    def test_markdown_unexpected_or_invalid_dates_rejected(self):
        for text in ('# No updates', MD.replace('2026-12-11', '2026-02-30'),
                     MD.replace('Date: 2026-12-11', 'Date: yesterday')):
            with self.subTest(text=text), self.assertRaises(ValueError):
                s.parse_extra('deepseek-updates', text.encode())

    def test_zcode_card_metadata_and_exact_hash(self):
        row = s.parse_extra('zcode-updates', ('<html><body>' + CARD + '</body></html>').encode())[0]
        self.assertEqual(row['published'], '2026-12-11')
        self.assertEqual(row['published_precision'], 'day')
        self.assertEqual(row['body_sha256'], hashlib.sha256(CARD.encode()).hexdigest())
        self.assertIn('1.2.0', row['source_record'])
        self.assertEqual(row['url'], s.EXTRA_SOURCES['zcode-updates'][0])
        self.assertNotIn('PRIVATE', json.dumps(row))

    def test_zcode_actual_anchor_and_separate_same_page_releases(self):
        html = CARD.replace('<h2>', '<h2 id="release-120">', 1) + CARD.replace('1.2.0', '1.1.0')
        rows = s.parse_extra('zcode-updates', html.encode())
        self.assertTrue(rows[0]['url'].endswith('#release-120'))
        self.assertNotEqual(rows[0]['source_record'], rows[1]['source_record'])

    def test_zcode_script_fake_heading_and_missing_date_rejected(self):
        for html in ('<script>' + CARD + '</script>', CARD.replace('Released Dec 11, 2026', 'Soon'),
                     CARD.replace('Released Dec 11, 2026', 'Released Feb 30, 2026'),
                     CARD.replace('</div><div><h2>', '<span>Released Dec 10, 2026</span></div><div><h2>')):
            with self.subTest(html=html), self.assertRaises(ValueError):
                s.parse_extra('zcode-updates', html.encode())

    def test_zcode_hash_includes_exact_spaced_closing_tag(self):
        card = CARD[:-6] + '</DIV >'
        row = s.parse_extra('zcode-updates', card.encode())[0]
        self.assertEqual(row['body_sha256'], hashlib.sha256(card.encode()).hexdigest())

    def test_feed_entry_limit(self):
        item = RSS[RSS.index(b'<item>'):RSS.index(b'</item>') + 7]
        with self.assertRaises(ValueError):
            s.parse_extra('google-blog', b'<rss><channel>' + item * 2001 + b'</channel></rss>')

    def test_release_filter_preserves_identity_tag_hash(self):
        rows = s.parse_extra('qwen-code-releases', json.dumps([release(), release(id=13, draft=True),
                                                             release(id=14, prerelease=True)]).encode())
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['source_id'], '12')
        self.assertEqual(rows[0]['version_id'], 'v1')
        self.assertEqual(rows[0]['body_sha256'], hashlib.sha256(b'PRIVATE BODY').hexdigest())
        self.assertNotIn('PRIVATE', json.dumps(rows))

    def test_release_each_dict_validated_and_repository_bound(self):
        for value in ({}, [None], [release(draft='false')], [release(id=True)],
                      [release(html_url='https://github.com/evil/repo/releases/tag/v1')],
                      [release(published_at='yesterday')], [release(body={})], [release(tag_name='')]):
            with self.subTest(value=value), self.assertRaises(ValueError):
                s.parse_extra('qwen-code-releases', json.dumps(value).encode())

    def test_release_missing_body_is_not_frozen_empty_body(self):
        row = s.parse_extra('qwen-code-releases', json.dumps([release(body=None)]).encode())[0]
        self.assertIsNone(row['body_sha256'])
        self.assertEqual(row['version_id'], 'v1')
        self.assertNotIn('version', row)
        zcode = s.parse_extra('zcode-updates', CARD.encode())[0]
        self.assertEqual(zcode['version_id'], '1.2.0')
        self.assertNotIn('version', zcode)
        self.assertIn('coding_comparison', s.SOURCE_COLUMNS['google-blog'])
        self.assertIn('coding_comparison', s.SOURCE_COLUMNS['deepseek-updates'])

    def test_release_missing_date_visible_not_substituted(self):
        row = s.parse_extra('qwen-code-releases', json.dumps([release(published_at=None)]).encode())[0]
        self.assertIsNone(row['published'])
        self.assertIn('missing_publication_date', row['metadata_warnings'])

    def test_parser_bounds_and_unknown_name(self):
        with self.assertRaises(ValueError):
            s.parse_extra('not-a-source', RSS)
        with self.assertRaises(ValueError):
            s.parse_extra('google-blog', b'x' * (8 * 1024 * 1024 + 1))
        with self.assertRaises(ValueError):
            s.parse_extra('qwen-code-releases', json.dumps([release()] * 2001).encode())


if __name__ == '__main__':
    unittest.main()
