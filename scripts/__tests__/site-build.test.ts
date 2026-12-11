import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { expect, it } from 'vitest';

it('builds a feed with this publication name and public site URL', () => {
  execFileSync(process.execPath, ['--import', 'tsx', 'scripts/build-site.ts'], { timeout: 30_000 });
  const feed = readFileSync('dist/feed.xml', 'utf8');
  expect(feed).toContain('<title>AI 小报</title>');
  expect(feed).toContain('https://advence-liz.github.io/ai-bulletin');
  expect(feed).not.toContain('<title>agents-radar</title>');
});
