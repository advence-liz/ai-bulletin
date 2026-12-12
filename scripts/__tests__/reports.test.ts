import { createHash } from 'node:crypto';
import { spawnSync } from 'node:child_process';
import { cpSync, existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, symlinkSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { afterEach, describe, expect, it, vi } from 'vitest';
import * as gate from '../publication-gate.ts';

const roots: string[] = [];
const date = '2026-12-12';
const name = 'ai-products-models';
const sha = (text: string) => createHash('sha256').update(text).digest('hex');
const markdown = `# AI 产品与模型观察 · ${date}\n\n<!-- ai-bulletin-claim:${'a'.repeat(64)} -->\n\n测试归属陈述，未独立实测。\n`;
const receipt = {
  schema_version: 1, policy: 'operator-publication-gate-v1', issue_date: date,
  draft_sha256: 'b'.repeat(64), content_sha256: sha(markdown),
  source: 'operator_attestation_not_authenticated', independent_confirmation: false,
  approval_scope: 'editorial_release_only', decision: 'approve', reviewed_at: `${date}T00:00:00Z`,
  checks: { final_text: true, scope_and_omissions: true },
  claims: [{ claim_id: 'a'.repeat(64), decision: 'approve', checks: {
    source_support: true, attribution: true, numbers_conditions: true, time_version: true, counterevidence: true,
  } }],
};
function root() {
  const directory = mkdtempSync(path.join(os.tmpdir(), 'approved-reports-'));
  roots.push(directory);
  mkdirSync(path.join(directory, 'issues'));
  return directory;
}
function report(directory: string) {
  const folder = path.join(directory, 'reports', date);
  mkdirSync(folder, { recursive: true });
  writeFileSync(path.join(folder, `${name}.md`), markdown);
  writeFileSync(path.join(folder, `${name}.review.json`), JSON.stringify(receipt));
  return folder;
}
function build(directory: string) {
  return spawnSync(process.execPath, ['--import', import.meta.resolve('tsx'), path.resolve('scripts/build-site.ts')],
    { cwd: directory, encoding: 'utf8', timeout: 30_000 });
}
afterEach(() => { vi.restoreAllMocks(); for (const directory of roots.splice(0)) rmSync(directory, { recursive: true, force: true }); });

describe('optional fixed-name approved reports', () => {
  it('allows absent reports and returns the validated frozen bytes', () => {
    const directory = root();
    expect(gate.checkReports(directory)).toEqual([]);
    report(directory);
    expect(gate.checkReports(directory)).toEqual([{ date, markdown }]);
  });
  it('includes reports in publication check CLI', async () => {
    const directory = root(), folder = report(directory), log = vi.spyOn(console, 'log').mockImplementation(() => {});
    await gate.runPublicationCli(['--mode', 'check'], directory);
    expect(log).toHaveBeenCalledWith(expect.stringContaining('1 report(s) validated'));
    writeFileSync(path.join(folder, `${name}.md`), markdown + 'changed');
    await expect(gate.runPublicationCli(['--mode', 'check'], directory)).rejects.toThrow(/hash/);
  });
  it.each(['markdown', 'receipt', 'unknown-file', 'unknown-directory', 'empty-date', 'invalid-date', 'top-file'])('rejects %s', kind => {
    const directory = root(), folder = report(directory);
    if (kind === 'markdown') rmSync(path.join(folder, `${name}.review.json`));
    if (kind === 'receipt') rmSync(path.join(folder, `${name}.md`));
    if (kind === 'unknown-file') writeFileSync(path.join(folder, 'ai-cli.md'), markdown);
    if (kind === 'unknown-directory') mkdirSync(path.join(folder, 'nested'));
    if (kind === 'empty-date') mkdirSync(path.join(directory, 'reports', '2026-12-13'));
    if (kind === 'invalid-date') mkdirSync(path.join(directory, 'reports', '2026-02-30'));
    if (kind === 'top-file') writeFileSync(path.join(directory, 'reports', 'note.md'), markdown);
    expect(() => gate.checkReports(directory)).toThrow();
  });
  it.each(['root', 'date', 'markdown', 'receipt'])('rejects a symlink at %s', kind => {
    const directory = root(), folder = report(directory);
    const target = kind === 'root' ? path.dirname(folder) : kind === 'date' ? folder : path.join(folder, `${name}.${kind === 'markdown' ? 'md' : 'review.json'}`);
    const moved = path.join(directory, 'moved');
    cpSync(target, moved, { recursive: true });
    rmSync(target, { recursive: true });
    symlinkSync(moved, target);
    expect(() => gate.checkReports(directory)).toThrow();
  });
  it.each(['md', 'review.json'])('rejects oversized or nonregular %s', extension => {
    const directory = root(), folder = report(directory), filename = path.join(folder, `${name}.${extension}`);
    writeFileSync(filename, 'x'.repeat(2 * 1024 * 1024 + 1));
    expect(() => gate.checkReports(directory)).toThrow();
    rmSync(filename); mkdirSync(filename);
    expect(() => gate.checkReports(directory)).toThrow();
  });
  it.each(['stale', 'identity', 'claim-limit', 'duplicate-json', 'date'])('keeps existing approval rules for %s', kind => {
    const directory = root(), folder = report(directory);
    const broken = structuredClone(receipt);
    if (kind === 'stale') broken.content_sha256 = 'c'.repeat(64);
    if (kind === 'identity') broken.independent_confirmation = true;
    if (kind === 'claim-limit') broken.claims = Array.from({ length: 19 }, (_, i) => ({ ...broken.claims[0], claim_id: sha(String(i)) }));
    if (kind === 'date') broken.issue_date = '2026-12-13';
    const json = JSON.stringify(broken);
    writeFileSync(path.join(folder, `${name}.review.json`), kind === 'duplicate-json' ? json.replace('"decision":"approve"', '"decision":"reject","decision":"approve"') : json);
    expect(() => gate.checkReports(directory)).toThrow();
  });
  it('requires a companion receipt even for frozen legacy daily bytes', () => {
    const directory = root(), folder = path.join(directory, 'reports', '2026-12-11');
    mkdirSync(folder, { recursive: true });
    writeFileSync(path.join(folder, `${name}.md`), readFileSync('issues/2026-12-11.md'));
    expect(() => gate.checkReports(directory)).toThrow();
  });
});

describe('report build preflight and upstream archive/RSS', () => {
  it('rejects invalid report bytes before changing existing dist or creating a build lock', () => {
    const directory = root(), folder = report(directory);
    mkdirSync(path.join(directory, 'dist')); writeFileSync(path.join(directory, 'dist', 'sentinel'), 'keep');
    writeFileSync(path.join(folder, `${name}.md`), markdown + 'changed');
    const result = build(directory);
    expect(result.status).not.toBe(0); expect(result.stderr).toContain('hash');
    expect(readFileSync(path.join(directory, 'dist', 'sentinel'), 'utf8')).toBe('keep');
    expect(existsSync(path.join(directory, '.audit-data'))).toBe(false);
  });
  it('copies both lanes and exposes the report with its Chinese label in archive and RSS', () => {
    const directory = root(); report(directory);
    writeFileSync(path.join(directory, 'issues', '2026-12-11.md'), readFileSync('issues/2026-12-11.md'));
    writeFileSync(path.join(directory, 'issues', `${date}.md`), markdown);
    writeFileSync(path.join(directory, 'issues', `${date}.review.json`), JSON.stringify(receipt));
    cpSync('vendor/agents-radar', path.join(directory, 'vendor/agents-radar'), { recursive: true });
    symlinkSync(path.resolve('node_modules'), path.join(directory, 'node_modules'));
    const result = build(directory);
    expect(result.stderr).toBe(''); expect(result.status).toBe(0);
    expect(readFileSync(path.join(directory, 'dist/digests', date, `${name}.md`), 'utf8')).toBe(markdown);
    expect(existsSync(path.join(directory, 'dist/digests', date, `${name}.review.json`))).toBe(false);
    expect(readFileSync(path.join(directory, 'dist/digests/2026-12-11/ai-daily.md'), 'utf8')).toBe(readFileSync('issues/2026-12-11.md', 'utf8'));
    expect(readFileSync(path.join(directory, 'dist/digests', date, 'ai-daily.md'), 'utf8')).toBe(markdown);
    expect(JSON.parse(readFileSync(path.join(directory, 'dist/manifest.json'), 'utf8')).dates).toEqual([
      { date, reports: ['ai-daily', name] }, { date: '2026-12-11', reports: ['ai-daily'] },
    ]);
    const feed = readFileSync(path.join(directory, 'dist/feed.xml'), 'utf8');
    expect(feed).toContain(`<title>AI 产品与模型观察 ${date}</title>`);
    expect(feed).toContain(`/#${date}/${name}`); expect(feed).toContain('/#2026-12-11/ai-daily');
    expect(readFileSync(path.join(directory, 'dist/index.html'), 'utf8')).toMatch(/'ai-products-models':\s*'AI 产品与模型观察'/);
  });
});
