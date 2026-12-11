"""Freeze bounded original evidence for unpublished review drafts; no model or publication."""

import argparse
import hashlib
import json
import re
import time
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path

from daily_candidates import ARXIV_ID, safe_link
from source_audit import Fetcher, lock, moment, parse_feed, save_json

LIMIT = 12000
ATOM = '{http://www.w3.org/2005/Atom}'
VERSION = re.compile('(' + ARXIV_ID + r')v([1-9]\d*)')
TAG = re.compile(r'rust-v\d+\.\d+\.\d+')


def allowed(url):
    try:
        p = urllib.parse.urlsplit(url)
        if p.scheme != 'https' or p.port not in (None, 443) or p.username or p.fragment:
            return False
        if p.hostname == 'export.arxiv.org' and p.path == '/api/query':
            query = urllib.parse.parse_qs(p.query, keep_blank_values=True)
            return set(query) == {'id_list'} and len(query['id_list']) == 1 and bool(
                VERSION.fullmatch(query['id_list'][0]))
        return p.hostname == 'api.github.com' and not p.query and bool(re.fullmatch(
            r'/repos/openai/codex/releases/tags/rust-v\d+\.\d+\.\d+', p.path))
    except (ValueError, TypeError):
        return False


def arxiv(row, fetch):
    version_id = row.get('version_id')
    if not isinstance(version_id, str) or not VERSION.fullmatch(version_id) or row.get('metadata_warnings'):
        raise ValueError('Explicit consistent paper version required; do not infer latest or v1')
    expected = VERSION.fullmatch(version_id)
    candidate = urllib.parse.urlsplit(row['url'])
    identity = re.fullmatch(r'/(?:abs|pdf)/(' + ARXIV_ID + r')(?:v([1-9]\d*))?(?:\.pdf)?', candidate.path)
    if candidate.hostname not in {'arxiv.org', 'export.arxiv.org'} or not identity or (
            identity.group(1) != expected.group(1) or
            (identity.group(2) and identity.group(2) != expected.group(2))):
        raise ValueError('Candidate URL and pinned paper identity disagree')
    data, _ = fetch.get('https://export.arxiv.org/api/query?' + urllib.parse.urlencode({'id_list': version_id}))
    parse_feed(data)  # Reuse DTD/entity rejection and feed admission before extracting text.
    root = ET.fromstring(data)
    entries = root.findall(ATOM + 'entry') if root.tag == ATOM + 'feed' else []
    if len(entries) != 1:
        raise ValueError('Expected exactly one pinned arXiv entry')
    entry = entries[0]
    parsed = urllib.parse.urlsplit(entry.findtext(ATOM + 'id', ''))
    if parsed.hostname not in {'arxiv.org', 'export.arxiv.org'} or parsed.path != '/abs/' + version_id:
        raise ValueError('Returned arXiv version differs from candidate')
    return {'url': 'https://arxiv.org/abs/' + version_id, 'text': entry.findtext(ATOM + 'summary', '').strip(),
            'evidence_type': 'author_abstract', 'coverage': 'abstract_only',
            'first_submitted': moment(entry.findtext(ATOM + 'published', '')).isoformat(),
            'version_submitted': moment(entry.findtext(ATOM + 'updated', '')).isoformat()}


def release(row, fetch):
    tag = row.get('title')
    if not isinstance(tag, str) or not TAG.fullmatch(tag):
        raise ValueError('Configured Codex release tag required')
    canonical = 'https://github.com/openai/codex/releases/tag/' + tag
    if row.get('url') != canonical:
        raise ValueError('Candidate release URL does not match tag')
    data, _ = fetch.get('https://api.github.com/repos/openai/codex/releases/tags/' + tag)
    result = json.loads(data)
    if not isinstance(result, dict) or result.get('tag_name') != tag or result.get('html_url') != canonical:
        raise ValueError('Returned release identity differs from candidate')
    if result.get('draft') or result.get('prerelease') or row.get('id') != f"github-release:{result.get('id')}":
        raise ValueError('Expected the same public formal release')
    body = result.get('body')
    if not isinstance(body, str) or hashlib.sha256(body.encode()).hexdigest() != row.get('body_sha256'):
        raise ValueError('Release body changed or candidate has no body hash; recollect before drafting')
    return {'url': canonical, 'text': body.strip(), 'evidence_type': 'publisher_release', 'coverage': 'release_body'}


def choose(group):
    rows = group.get('items')
    if not isinstance(rows, list) or not rows:
        raise ValueError('Review group has no candidate records')
    papers = [row for row in rows if row.get('source') == 'arxiv-cs-ai']
    if papers:
        return max(papers, key=lambda row: (row.get('version') or 0, row.get('source_id') or ''))
    releases = [row for row in rows if row.get('source') == 'codex-releases' and TAG.fullmatch(row.get('title', ''))]
    if releases:
        return max(releases, key=lambda row: tuple(int(part) for part in row['title'][6:].split('.')))
    return rows[0]


def build(queue, fetch):
    shortlist = queue.get('shortlist')
    if queue.get('publishable') is not False or not isinstance(shortlist, list) or len(shortlist) > 6:
        raise ValueError('Expected an unpublished review queue with at most six groups')
    run = queue.get('candidate_run')
    if not isinstance(run, dict) or not isinstance(run.get('run_id'), str) or not run['run_id']:
        raise ValueError('Candidate run provenance required; recollect legacy inputs')
    moment(run['generated_at'])
    pack = {'schema_version': 1, 'publishable': False, 'candidate_run': run,
            'evidence': [], 'failures': [], 'skipped': []}
    for source, status in queue.get('source_status', {}).items():
        if status.get('status') != 'ok':
            pack['failures'].append({'group_id': 'collection', 'source': source,
                                     'reason': str(status.get('error', 'source collection failed'))})
    for source in queue.get('missing_sources', []):
        pack['failures'].append({'group_id': 'collection', 'source': source, 'reason': 'configured source missing'})
    seen = set()
    for group in shortlist:
        group_id = group.get('id')
        if not isinstance(group_id, str) or not group_id or group_id in seen or group.get('publishable') is not False:
            raise ValueError('Invalid or duplicate unpublished group identity')
        seen.add(group_id)
        source = 'unknown'
        try:
            row = choose(group)
            source = row.get('source', 'unknown')
            if source not in {'arxiv-cs-ai', 'codex-releases'}:
                pack['skipped'].append({'group_id': group_id, 'source': source,
                                        'reason': 'No verified original-evidence extractor for this source'})
                continue
            if not safe_link(row.get('url')):
                raise ValueError('Invalid candidate URL')
            result = arxiv(row, fetch) if source == 'arxiv-cs-ai' else release(row, fetch)
            if not result['text'] or len(result['text']) > LIMIT:
                raise ValueError('Evidence missing or exceeds 12000 characters; not silently truncated')
            digest = hashlib.sha256(result['text'].encode()).hexdigest()
            evidence = {'id': hashlib.sha256((group_id + result['url'] + digest).encode()).hexdigest()[:24],
                        'group_id': group_id, 'source': source, 'title': row['title'], 'sha256': digest,
                        **{key: row.get(key) for key in ('source_id', 'version_id', 'announce_type', 'date_basis', 'published')},
                        **result}
            pack['evidence'].append(evidence)
        except Exception as exc:
            pack['failures'].append({'group_id': group_id, 'source': source, 'reason': f'{type(exc).__name__}: {exc}'})
    return pack


def export(root, pack):
    root = check_output(root)
    root.mkdir(parents=True, exist_ok=True)
    check_output(root / 'evidence-pack.json')
    check_output(root / 'evidence-pack.json.tmp')
    save_json(root / 'evidence-pack.json', pack)


def check_output(path):
    requested = Path(path).absolute()
    for part in [*reversed(requested.parents), requested]:
        system_alias = str(part) in {'/var', '/tmp'} and str(part.resolve()) == '/private' + str(part)
        if part.is_symlink() and not system_alias:
            raise ValueError('Runtime output path must not contain symlinks')
    root, base = requested.resolve(), Path.cwd().resolve()
    if root == base or (root.is_relative_to(base) and not root.is_relative_to(base / '.audit-data')):
        raise ValueError('Use a private runtime directory, never the repository publication or source tree')
    return root


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', default='.audit-data/daily-candidates/export/editorial-decisions.json')
    parser.add_argument('--output', default='.audit-data/editorial-evidence')
    parser.add_argument('--time-budget', type=int, choices=range(30, 181), default=120)
    args = parser.parse_args()
    path = Path(args.input)
    if path.stat().st_size > 16 * 1024 * 1024:
        raise ValueError('Queue input exceeds 16 MiB')
    queue = json.loads(path.read_text(encoding='utf-8'))
    root = check_output(args.output)
    check_output(root / '.lock')
    with lock(root):
        raw = check_output(root / 'raw' / str(time.time_ns()))
        raw.mkdir(parents=True)
        fetch = Fetcher(raw, time.monotonic() + args.time_budget, allowed_url=allowed)
        pack = build(queue, fetch)
        save_json(raw / 'requests.json', fetch.requests)
        export(root / 'export', pack)
    print(f"Original evidence: {len(pack['evidence'])}; failed: {len(pack['failures'])}; "
          f"skipped: {len(pack['skipped'])}; publishable=false")
    raise SystemExit(int(bool(pack['failures'])))


if __name__ == '__main__':
    main()
