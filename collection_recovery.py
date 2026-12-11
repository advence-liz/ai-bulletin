"""Bounded closed-window observations; snapshot success never means historical completeness."""

import argparse
import copy
import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

from daily_candidates import SOURCES
from daily_candidates import run as collect
from editorial_evidence import check_output
from source_audit import lock, moment, save_json

MAX_STATE_BYTES = 64 * 1024
GAP_STATUS = 'needs_archive_review'
READING_ZONE = timezone(timedelta(hours=8))


def empty_state():
    return {'schema_version': 1, 'sources': {}}


def midnight(value):
    parsed = moment(value)
    if parsed.hour != 16 or parsed.minute or parsed.second or parsed.microsecond:
        raise ValueError('State windows must end at Beijing midnight, represented as 16:00 UTC')
    return parsed


def validate_state(state):
    if not isinstance(state, dict) or set(state) != {'schema_version', 'sources'} or state['schema_version'] != 1:
        raise ValueError('Unsupported collection state')
    if not isinstance(state['sources'], dict) or set(state['sources']) - SOURCES.keys():
        raise ValueError('Unknown state source')
    for record in state['sources'].values():
        if not isinstance(record, dict) or not {'observed_until', 'gaps'} <= record.keys() or set(record) - {
                'observed_until', 'gaps', 'last_run_id', 'snapshot_sha256'}:
            raise ValueError('Invalid state record; public ledger stores no private context')
        end = midnight(record['observed_until'])
        if not isinstance(record['gaps'], list) or len(record['gaps']) > 64:
            raise ValueError('Invalid or excessive gaps')
        for gap in record['gaps']:
            if not isinstance(gap, dict) or set(gap) != {'start', 'end', 'status'} or gap['status'] != GAP_STATUS:
                raise ValueError('Invalid gap state')
            if not midnight(gap['start']) < midnight(gap['end']) <= end:
                raise ValueError('Invalid gap interval')
        if 'snapshot_sha256' in record and not re.fullmatch(r'[a-f0-9]{64}', record['snapshot_sha256']):
            raise ValueError('Invalid snapshot hash')
        if 'last_run_id' in record and not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', record['last_run_id']):
            raise ValueError('Invalid run ID')


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate state key')
        result[key] = value
    return result


def load_state(path):
    path = Path(path)
    if not path.exists():
        return empty_state()
    if path.stat().st_size > MAX_STATE_BYTES:
        raise ValueError('State exceeds 64 KiB')
    state = json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique_object)
    validate_state(state)
    return state


def plan(state, now, lookback_days=3, refresh=False):
    validate_state(state)
    if now.tzinfo is None or not 1 <= lookback_days <= 7:
        raise ValueError('Aware current time and lookback of 1..7 days required')
    end = now.astimezone(READING_ZONE).replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
    latest = end - timedelta(days=1)
    cuts, due = [], []
    for name in SOURCES:
        cut = midnight(state['sources'][name]['observed_until']) if name in state['sources'] else latest
        if cut > end:
            raise ValueError('State watermark is in the future')
        if cut < end or refresh:
            due.append(name)
            cuts.append(min(cut, latest))
    start = max(min(cuts, default=latest), end - timedelta(days=lookback_days))
    return {'start': start.isoformat(), 'end': end.isoformat(), 'has_work': bool(due), 'due_sources': due,
            'lookback_days': lookback_days, 'archive_complete': False,
            'scope': 'Closed-window snapshot observation only; missed history requires archive review'}


def merge_gaps(gaps):
    merged = []
    for gap in sorted(gaps, key=lambda item: item['start']):
        if merged and midnight(gap['start']) <= midnight(merged[-1]['end']):
            merged[-1]['end'] = max(merged[-1]['end'], gap['end'])
        else:
            merged.append(dict(gap))
    if len(merged) > 64:
        # Conservatively retain an enclosing older gap rather than silently forgetting it.
        older = merged[:-63]
        merged = [{'start': older[0]['start'], 'end': older[-1]['end'], 'status': GAP_STATUS}] + merged[-63:]
    return merged


def advance(state, planned, report):
    validate_state(state)
    if report.get('start') != planned['start'] or report.get('end') != planned['end']:
        raise ValueError('Collector window does not match recovery plan')
    new = copy.deepcopy(state)
    end = midnight(planned['end'])
    latest = end - timedelta(days=1)
    for name in SOURCES:
        source = report.get('sources', {}).get(name, {})
        if source.get('status') != 'ok':
            continue  # Failed source retains its watermark and stays due on rerun.
        old = new['sources'].get(name)
        gaps = copy.deepcopy(old['gaps']) if old else []
        if old and midnight(old['observed_until']) < latest:
            gaps.append({'start': old['observed_until'], 'end': latest.isoformat(), 'status': GAP_STATUS})
        digest = source.get('request', {}).get('sha256')
        if not isinstance(digest, str) or not re.fullmatch(r'[a-f0-9]{64}', digest):
            raise ValueError('Successful observation needs a response hash')
        new['sources'][name] = {'observed_until': end.isoformat(), 'gaps': merge_gaps(gaps),
                                'last_run_id': report['run_id'], 'snapshot_sha256': digest}
    validate_state(new)
    return new


def output_flag(has_work):
    if os.environ.get('GITHUB_OUTPUT'):
        with Path(os.environ['GITHUB_OUTPUT']).open('a', encoding='utf-8') as stream:
            stream.write(f'has_work={str(has_work).lower()}\n')


def run_recovery(args):
    root = check_output(args.output)
    check_output(root / 'raw')
    check_output(root / '.lock')
    controller = check_output(root / '.recovery-controller')
    check_output(controller / '.lock')
    export = check_output(root / 'export')
    for name in ('recovery-plan.json', 'collection-state.proposed.json', 'candidates.json', 'candidates.md'):
        check_output(export / name)
        check_output(export / (name + '.tmp'))
    # Separate controller lock avoids nesting the collector's existing output lock.
    with lock(controller):
        state = load_state(args.state)
        planned = plan(state, moment(args.now) if args.now else datetime.now(timezone.utc), args.lookback_days, args.refresh)
        export.mkdir(parents=True, exist_ok=True)
        save_json(export / 'recovery-plan.json', planned)
        output_flag(planned['has_work'])
        if not planned['has_work']:
            print('Closed window already observed; zero network/model calls. No fresh candidates produced; ignore earlier exports.')
            return 0
        code = collect(SimpleNamespace(start=planned['start'], end=planned['end'], output=str(root), time_budget=args.time_budget))
        report = json.loads((export / 'candidates.json').read_text())
        proposed = advance(state, planned, report)
        save_json(export / 'collection-state.proposed.json', proposed)
        print(f"Recovery proposal: {len(proposed['sources'])} source watermarks; "
              f"{sum(len(v['gaps']) for v in proposed['sources'].values())} history gaps need archive review")
        print('State is proposed only; persist after downstream queue/evidence success. No historical completeness claim.')
        return code


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--state', default='state/collection.json')
    parser.add_argument('--output', default='.audit-data/daily-candidates')
    parser.add_argument('--lookback-days', type=int, choices=range(1, 8), default=3)
    parser.add_argument('--time-budget', type=int, choices=range(30, 181), default=180)
    parser.add_argument('--refresh', action='store_true')
    parser.add_argument('--now', help='Aware ISO time; primarily for reproducible local checks')
    raise SystemExit(run_recovery(parser.parse_args()))


if __name__ == '__main__':
    main()
