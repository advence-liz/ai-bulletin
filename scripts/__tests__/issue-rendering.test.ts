import { readFileSync, readdirSync } from 'node:fs';
import { marked } from 'marked';
import { describe, expect, it } from 'vitest';

describe('published issue rendering', () => {
  for (const file of readdirSync('issues').filter(file => /^\d{4}-\d{2}-\d{2}\.md$/.test(file))) {
    it(`${file} renders emphasis without leaking Markdown delimiters`, () => {
      const html = marked.parse(readFileSync(`issues/${file}`, 'utf8')) as string;
      expect(html).not.toContain('**');
      expect(html).toContain('<h1>');
      expect(html).toContain('<strong>');
      const details = (html.match(/<details>/g) ?? []).length;
      expect((html.match(/<\/details>/g) ?? []).length).toBe(details);
    });
  }
});

describe('December 11 editorial review corrections', () => {
  const raw = readFileSync('issues/2026-12-11.md', 'utf8');
  it('puts the time-sensitive migration first and lists affected models', () => {
    expect(raw.match(/^## (.+)$/m)?.[1]).toContain('Copilot');
    expect(raw).toContain('| Kimi K3 |');
    expect(raw).toContain('| Claude Haiku 4.5 |');
  });
  it('records paper version dates and keeps production notes collapsed', () => {
    expect(raw.match(/论文 v1：2026-12-10/g)).toHaveLength(2);
    expect(raw.match(/北京时间 12 月 11 日 00:02:\d{2}，今日提交/g)).toHaveLength(2);
    const html = marked.parse(raw) as string;
    expect(html).toMatch(/<details>[\s\S]*8 MiB[\s\S]*<\/details>/);
  });
});
