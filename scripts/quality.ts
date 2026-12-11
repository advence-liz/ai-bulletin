export interface Summary { source_id: string; summary: string; evidence_type: 'publisher_claim' }
export function validateResult(value: unknown, sourceId: string): asserts value is Summary {
  if (!value || typeof value !== 'object') throw new Error('Expected object');
  const v = value as Record<string, unknown>;
  if (Object.keys(v).sort().join(',') !== 'evidence_type,source_id,summary') throw new Error('Unexpected fields');
  if (v.source_id !== sourceId || v.evidence_type !== 'publisher_claim') throw new Error('Invalid attribution');
  if (typeof v.summary !== 'string' || !/[一-鿿]/.test(v.summary) || v.summary.length > 600) throw new Error('Expected bounded Chinese summary');
}
