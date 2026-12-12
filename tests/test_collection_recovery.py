import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import collection_recovery as r

NOW = datetime(2026, 12, 13, 1, tzinfo=timezone.utc)


def state(until='2026-12-11T16:00:00+00:00'):
    return {'schema_version': 1, 'sources': {name: {'observed_until': until, 'gaps': []} for name in r.SOURCES}}


def report(plan, failed=None):
    return {'run_id': 'fixture-run', 'generated_at': '2026-12-12T09:00:00+00:00',
            'start': plan['start'], 'end': plan['end'],
            'sources': {name: {'status': 'failed'} if name == failed else {
                'status': 'ok', 'request': {'sha256': 'a' * 64}, 'items': []} for name in r.SOURCES}}


class RecoveryTests(unittest.TestCase):
    def test_new_sources_seed_only_latest_closed_day_without_resetting_existing_watermarks(self):
        old = state('2026-12-12T16:00:00+00:00')
        original_names = {'openai-news', 'simon-willison', 'arxiv-cs-ai', 'codex-releases'}
        old['sources'] = {name: record for name, record in old['sources'].items() if name in original_names}
        planned = r.plan(old, NOW)
        self.assertEqual(set(planned['due_sources']), set(r.SOURCES) - original_names)
        self.assertEqual(planned['start'], '2026-12-11T16:00:00+00:00')
        updated = r.advance(old, planned, report(planned))
        self.assertTrue(all(not row['gaps'] for row in updated['sources'].values()))
        self.assertFalse(r.plan(updated, NOW)['has_work'])
        self.assertTrue(all(old['sources'][name]['observed_until'] == planned['end'] for name in original_names))

    def test_first_run_uses_last_closed_beijing_day_without_fake_history(self):
        plan = r.plan(r.empty_state(), NOW)
        self.assertEqual(plan['start'], '2026-12-11T16:00:00+00:00')
        self.assertEqual(plan['end'], '2026-12-12T16:00:00+00:00')
        self.assertTrue(plan['has_work'])
        self.assertFalse(plan['archive_complete'])

    def test_completed_closed_window_skips_all_network_without_refresh(self):
        plan = r.plan(state('2026-12-12T16:00:00+00:00'), NOW)
        self.assertFalse(plan['has_work'])
        self.assertTrue(r.plan(state('2026-12-12T16:00:00+00:00'), NOW, refresh=True)['has_work'])

    def test_catchup_is_bounded_and_old_gap_is_preserved_not_claimed_recovered(self):
        old = state('2026-12-01T16:00:00+00:00')
        plan = r.plan(old, NOW, lookback_days=3)
        self.assertEqual(plan['start'], '2026-12-09T16:00:00+00:00')
        updated = r.advance(old, plan, report(plan))
        source = updated['sources']['arxiv-cs-ai']
        self.assertEqual(source['observed_until'], plan['end'])
        self.assertEqual(source['gaps'][0]['start'], '2026-12-01T16:00:00+00:00')
        self.assertEqual(source['gaps'][0]['end'], '2026-12-11T16:00:00+00:00')
        self.assertEqual(source['gaps'][0]['status'], 'needs_archive_review')
        self.assertNotIn('covered_until', source)

    def test_failed_source_does_not_advance_and_retry_is_still_due(self):
        old = state()
        planned = r.plan(old, NOW)
        updated = r.advance(old, planned, report(planned, failed='arxiv-cs-ai'))
        self.assertEqual(updated['sources']['arxiv-cs-ai']['observed_until'], old['sources']['arxiv-cs-ai']['observed_until'])
        self.assertEqual(updated['sources']['openai-news']['observed_until'], planned['end'])
        self.assertTrue(r.plan(updated, NOW)['has_work'])

    def test_existing_gap_survives_refresh_and_adjacent_gaps_compact(self):
        old = state('2026-12-01T16:00:00+00:00')
        p = r.plan(old, NOW)
        current = r.advance(old, p, report(p))
        p2 = r.plan(current, datetime(2026, 12, 15, tzinfo=timezone.utc))
        current = r.advance(current, p2, report(p2))
        gaps = current['sources']['arxiv-cs-ai']['gaps']
        self.assertEqual(len(gaps), 2)
        self.assertEqual(gaps[0]['status'], 'needs_archive_review')

    def test_state_has_no_titles_bodies_errors_or_private_preferences(self):
        p = r.plan(state(), NOW)
        updated = r.advance(state(), p, report(p))
        self.assertEqual(set(updated['sources']['openai-news']), {'observed_until', 'gaps', 'last_run_id', 'snapshot_sha256'})

    def test_invalid_state_and_future_watermark_are_rejected(self):
        for value in ({'schema_version': 9, 'sources': {}}, state('2027-01-01T16:00:00+00:00'),
                      state('2026-12-11T12:00:00+00:00')):
            with self.assertRaises(ValueError):
                r.plan(value, NOW)

    def test_negative_or_excessive_lookback_is_rejected(self):
        for days in (0, 8):
            with self.assertRaises(ValueError):
                r.plan(state(), NOW, lookback_days=days)

    def test_state_commit_proposal_requires_exact_collector_window(self):
        p = r.plan(state(), NOW)
        source = report(p)
        source['end'] = '2026-12-13T16:00:00+00:00'
        with self.assertRaises(ValueError):
            r.advance(state(), p, source)

    def test_proposed_state_does_not_mutate_the_persisted_state(self):
        old = state()
        p = r.plan(old, NOW)
        new = r.advance(old, p, report(p))
        self.assertNotEqual(old, new)
        self.assertEqual(old['sources']['openai-news']['observed_until'], '2026-12-11T16:00:00+00:00')

    def test_untrusted_state_fields_are_rejected(self):
        value = state()
        value['sources']['openai-news']['private_interest'] = 'never publish'
        with self.assertRaises(ValueError):
            r.plan(value, NOW)

    def test_empty_seed_state_can_be_loaded(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'state.json'
            self.assertEqual(r.load_state(path), r.empty_state())


if __name__ == '__main__':
    unittest.main()


class RecoveryOutputTests(unittest.TestCase):
    def args(self, root):
        return SimpleNamespace(state=str(root / 'state.json'), output=str(root / 'out'),
                               now=NOW.isoformat(), lookback_days=3, refresh=False, time_budget=30)

    def test_recovery_temp_symlink_rejected_before_collection(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            export = root / 'out' / 'export'
            export.mkdir(parents=True)
            victim = root / 'victim'
            victim.write_text('unchanged')
            (export / 'recovery-plan.json.tmp').symlink_to(victim)
            with patch.object(r, 'collect') as collector, self.assertRaises(ValueError):
                r.run_recovery(self.args(root))
            collector.assert_not_called()
            self.assertEqual(victim.read_text(), 'unchanged')

    def test_concurrent_controller_fast_rejects_before_collection(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with r.lock(root / 'out' / '.recovery-controller'):
                with patch.object(r, 'collect') as collector, self.assertRaises(RuntimeError):
                    r.run_recovery(self.args(root))
                collector.assert_not_called()

    def test_completed_state_skips_collector_and_labels_old_exports_stale(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'state.json').write_text(json.dumps(state('2026-12-12T16:00:00+00:00')))
            with patch.object(r, 'collect') as collector:
                self.assertEqual(r.run_recovery(self.args(root)), 0)
                collector.assert_not_called()
            planned = json.loads((root / 'out' / 'export' / 'recovery-plan.json').read_text())
            self.assertFalse(planned['has_work'])
