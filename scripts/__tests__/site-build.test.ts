import { execFileSync, spawnSync } from 'node:child_process';
import { existsSync, mkdtempSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { expect, it } from 'vitest';

it('builds a feed with this publication name and public site URL', () => {
  execFileSync(process.execPath, ['--import', 'tsx', 'scripts/build-site.ts'], { timeout: 30_000 });
  const feed = readFileSync('dist/feed.xml', 'utf8');
  expect(feed).toContain('<title>AI 小报</title>');
  expect(feed).toContain('https://advence-liz.github.io/ai-bulletin');
  expect(feed).not.toContain('<title>agents-radar</title>');
});

it('refuses unreviewed issue bytes before creating any deployable output', () => {
  const root=mkdtempSync(path.join(os.tmpdir(),'publication-build-'));
  try {
    mkdirSync(path.join(root,'issues'));
    writeFileSync(path.join(root,'issues/2026-12-12.md'),'# Unreviewed new issue\n');
    const result=spawnSync(process.execPath,['--import',import.meta.resolve('tsx'),path.resolve('scripts/build-site.ts')],
      {cwd:root,encoding:'utf8',timeout:30_000});
    expect(result.status).not.toBe(0);
    expect(result.stderr).toContain('editorial approval receipt');
    expect(existsSync(path.join(root,'dist'))).toBe(false);
  } finally {rmSync(root,{recursive:true,force:true});}
});

it('refuses a concurrent build without stealing its output lock',()=>{
  const root=mkdtempSync(path.join(os.tmpdir(),'publication-build-lock-'));
  try {
    mkdirSync(path.join(root,'issues'));
    writeFileSync(path.join(root,'issues/2026-12-11.md'),readFileSync('issues/2026-12-11.md'));
    const lock=path.join(root,'.audit-data/.site-build.lock');mkdirSync(lock,{recursive:true});
    const result=spawnSync(process.execPath,['--import',import.meta.resolve('tsx'),path.resolve('scripts/build-site.ts')],
      {cwd:root,encoding:'utf8',timeout:30_000});
    expect(result.status).not.toBe(0);expect(result.stderr).toContain('Build output lock');
    expect(existsSync(lock)).toBe(true);expect(existsSync(path.join(root,'dist'))).toBe(false);
  } finally {rmSync(root,{recursive:true,force:true});}
});
