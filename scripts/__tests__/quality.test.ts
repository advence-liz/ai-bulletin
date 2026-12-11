import { describe, it, expect } from 'vitest';
import { validateResult } from '../quality.ts';

describe('release summary quality gate', () => {
  const valid = { source_id: 'release-1', summary: '项目发布新版本，具体功能依据发行说明。', evidence_type: 'publisher_claim' };
  it('accepts source-bound Chinese summaries', () => expect(() => validateResult(valid, 'release-1')).not.toThrow());
  it('rejects invented sources', () => expect(() => validateResult({...valid, source_id: 'fake'}, 'release-1')).toThrow());
  it('rejects English fallback', () => expect(() => validateResult({...valid, summary: 'New release'}, 'release-1')).toThrow());
  it('rejects independent-verification claim and extra URLs', () => {
    expect(() => validateResult({...valid, evidence_type: 'verified'}, 'release-1')).toThrow();
    expect(() => validateResult({...valid, url: 'https://fake.test'}, 'release-1')).toThrow();
  });
});
