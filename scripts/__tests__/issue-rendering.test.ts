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
    });
  }
});
