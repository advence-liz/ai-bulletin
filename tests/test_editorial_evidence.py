import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import editorial_evidence as e

PUB = '2026-12-11T05:00:00+00:00'


def row(source='arxiv-cs-ai', version=3):
    return {'id': 'arxiv:2405.16640', 'source': source, 'title': 'Language model survey',
            'url': 'https://arxiv.org/abs/2405.16640', 'published': PUB,
            'source_id': f'oai:arXiv.org:2405.16640v{version}' if version else None,
            'version_id': f'2405.16640v{version}' if version else None, 'version': version,
            'work_id': '2405.16640', 'announce_type': 'replace', 'metadata_warnings': [],
            'date_basis': 'announcement; not first submission'}


def queue(items=None):
    return {'publishable': False, 'candidate_run': {'run_id': 'fixture', 'generated_at': PUB},
            'source_status': {}, 'missing_sources': [],
            'shortlist': [{'id': 'group1', 'items': items or [row()], 'publishable': False}]}


def atom(version=3, abstract='Authors describe expanded analysis of agentic data and verifiers.'):
    return (f'<feed xmlns="http://www.w3.org/2005/Atom"><entry>'
            f'<id>http://arxiv.org/abs/2405.16640v{version}</id><title>Language model survey</title>'
            '<published>2024-05-26T17:31:21Z</published><updated>2026-12-09T17:50:47Z</updated>'
            f'<summary>{abstract}</summary></entry></feed>').encode()


class Fetch:
    def __init__(self, data):
        self.data, self.calls = data, []

    def get(self, url):
        self.calls.append(url)
        return self.data, {'sha256': hashlib.sha256(self.data).hexdigest()}


class EvidenceTests(unittest.TestCase):
    def test_pins_version_preserves_announcement_and_adds_submission_dates(self):
        fetch = Fetch(atom())
        pack = e.build(queue(), fetch)
        self.assertEqual(fetch.calls, ['https://export.arxiv.org/api/query?id_list=2405.16640v3'])
        evidence = pack['evidence'][0]
        self.assertEqual(evidence['url'], 'https://arxiv.org/abs/2405.16640v3')
        self.assertEqual(evidence['published'], PUB)
        self.assertEqual(evidence['first_submitted'], '2024-05-26T17:31:21+00:00')
        self.assertEqual(evidence['version_submitted'], '2026-12-09T17:50:47+00:00')
        self.assertEqual(evidence['announce_type'], 'replace')
        self.assertEqual(evidence['coverage'], 'abstract_only')
        self.assertEqual(evidence['evidence_type'], 'author_abstract')
        self.assertEqual(evidence['sha256'], hashlib.sha256(evidence['text'].encode()).hexdigest())
        self.assertFalse(pack['publishable'])

    def test_wrong_version_empty_or_oversized_abstract_are_failures_not_partial_evidence(self):
        for data in (atom(version=2), atom(abstract=''), atom(abstract='x' * 12001)):
            with self.subTest(data=data[:60]):
                pack = e.build(queue(), Fetch(data))
                self.assertEqual(pack['evidence'], [])
                self.assertEqual(len(pack['failures']), 1)

    def test_highest_explicit_version_only_and_unknown_version_is_not_guessed(self):
        fetch = Fetch(atom())
        pack = e.build(queue([row(version=1), row(version=3)]), fetch)
        self.assertEqual(len(fetch.calls), 1)
        self.assertEqual(pack['evidence'][0]['version_id'], '2405.16640v3')
        fetch = Fetch(atom())
        pack = e.build(queue([row(version=None)]), fetch)
        self.assertEqual(fetch.calls, [])
        self.assertEqual(pack['evidence'], [])
        self.assertEqual(len(pack['failures']), 1)

    def test_metadata_conflict_blocks_fetch(self):
        candidate = row()
        candidate['metadata_warnings'] = ['arxiv_guid_url_identity_mismatch']
        fetch = Fetch(atom())
        self.assertEqual(e.build(queue([candidate]), fetch)['evidence'], [])
        self.assertEqual(fetch.calls, [])

    def test_candidate_url_and_version_id_must_agree_before_fetch(self):
        for url in ('https://arxiv.org/abs/2612.16984', 'https://arxiv.org/abs/2405.16640v2',
                    'https://example.org/abs/2405.16640v3'):
            candidate = dict(row(), url=url)
            fetch = Fetch(atom())
            self.assertEqual(e.build(queue([candidate]), fetch)['evidence'], [])
            self.assertEqual(fetch.calls, [])

    def test_publication_directories_are_not_valid_output_roots(self):
        base = Path.cwd()
        for root in (base, base / 'issues', base / 'dist', base / 'scripts'):
            with self.assertRaises(ValueError):
                e.check_output(root)
        self.assertEqual(e.check_output(base / '.audit-data' / 'fixture'), base / '.audit-data' / 'fixture')

    def test_release_body_is_pinned_and_changed_body_fails(self):
        body = 'Publisher describes a TUI fix; this is not independent testing.'
        candidate = dict(row('codex-releases'), id='github-release:1', title='rust-v0.177.1',
                         url='https://github.com/openai/codex/releases/tag/rust-v0.177.1',
                         body_sha256=hashlib.sha256(body.encode()).hexdigest())
        response = json.dumps({'id': 1, 'tag_name': candidate['title'], 'html_url': candidate['url'],
                               'body': body, 'draft': False, 'prerelease': False}).encode()
        fetch = Fetch(response)
        evidence = e.build(queue([candidate]), fetch)['evidence'][0]
        self.assertEqual(evidence['coverage'], 'release_body')
        self.assertEqual(fetch.calls, ['https://api.github.com/repos/openai/codex/releases/tags/rust-v0.177.1'])
        candidate['body_sha256'] = '0' * 64
        self.assertEqual(e.build(queue([candidate]), Fetch(response))['evidence'], [])

    def test_unsupported_source_and_collection_failures_remain_visible(self):
        q = queue([row('simon-willison')])
        q['source_status'] = {'openai-news': {'status': 'failed', 'error': 'fixture timeout'}}
        q['missing_sources'] = ['codex-releases']
        fetch = Fetch(atom())
        pack = e.build(q, fetch)
        self.assertEqual(fetch.calls, [])
        self.assertEqual(len(pack['skipped']), 1)
        self.assertEqual(len(pack['failures']), 2)

    def test_fetch_allowlist_is_exact_not_arbitrary_candidate_url(self):
        self.assertTrue(e.allowed('https://export.arxiv.org/api/query?id_list=2405.16640v3'))
        self.assertTrue(e.allowed('https://api.github.com/repos/openai/codex/releases/tags/rust-v0.177.1'))
        for url in ('https://evil.test/feed', 'https://export.arxiv.org/api/query?id_list=2405.16640',
                    'https://api.github.com/repos/evil/other/releases/tags/rust-v0.177.1',
                    'https://export.arxiv.org:444/api/query?id_list=2405.16640v3',
                    'https://user@export.arxiv.org/api/query?id_list=2405.16640v3'):
            self.assertFalse(e.allowed(url))

    def test_rejects_excessive_input_and_publishable_queue(self):
        for q in (dict(queue(), publishable=True), dict(queue(), shortlist=queue()['shortlist'] * 7)):
            with self.assertRaises(ValueError):
                e.build(q, Fetch(atom()))

    def test_empty_queue_does_not_fetch_or_fabricate_evidence(self):
        q = dict(queue(), shortlist=[])
        fetch = Fetch(atom())
        self.assertEqual(e.build(q, fetch)['evidence'], [])
        self.assertEqual(fetch.calls, [])

    def test_export_symlink_cannot_redirect_evidence_to_publication_directory(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            publication = root / 'issues'
            publication.mkdir()
            output = root / '.audit-data' / 'evidence'
            output.mkdir(parents=True)
            (output / 'export').symlink_to(publication, target_is_directory=True)
            with self.assertRaises(ValueError):
                e.export(output / 'export', e.build(queue(), Fetch(atom())))
            self.assertEqual(list(publication.iterdir()), [])

    def test_temporary_export_symlink_does_not_overwrite_other_files(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            protected = root / 'keep.txt'
            protected.write_text('unchanged')
            output = root / 'export'
            output.mkdir()
            (output / 'evidence-pack.json.tmp').symlink_to(protected)
            with self.assertRaises(ValueError):
                e.export(output, e.build(queue(), Fetch(atom())))
            self.assertEqual(protected.read_text(), 'unchanged')

    def test_export_contains_pack_only_not_raw_response(self):
        with tempfile.TemporaryDirectory() as folder:
            e.export(Path(folder), e.build(queue(), Fetch(atom())))
            self.assertEqual({p.name for p in Path(folder).iterdir()}, {'evidence-pack.json'})


if __name__ == '__main__':
    unittest.main()
