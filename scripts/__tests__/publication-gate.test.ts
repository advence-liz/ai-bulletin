import { createHash } from 'node:crypto';
import { mkdtemp, mkdir, readFile, rm, writeFile } from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import { describe, it, expect, vi } from 'vitest';
import { generateDraft } from '../draft-editorial.ts';
import { preparePublication, stagePublication, validateIssue, writePublication, runPublicationCli, type PublicationReview } from '../publication-gate.ts';

const hash = (text: string) => createHash('sha256').update(text).digest('hex');
async function fixture() {
  const text = 'The authors report 12 benchmark tasks. Independent validation remains necessary.';
  return generateDraft(JSON.stringify({schema_version:1,publishable:false,candidate_run:{run_id:'fixture',generated_at:'2026-12-11T00:00:00Z'},
    failures:[],skipped:[],evidence:[{id:'e1',group_id:'g1',source:'arxiv-cs-ai',title:'Coding benchmark',
      url:'https://arxiv.org/abs/2612.12345v1',text,sha256:hash(text),evidence_type:'author_abstract',coverage:'abstract_only',
      source_id:'oai:arXiv.org:2612.12345v1',version_id:'2612.12345v1',announce_type:'new',date_basis:'announcement',published:'2026-12-11T00:00:00Z'}]}),
    {provider:{call:vi.fn().mockResolvedValue(JSON.stringify({groups:[{group_id:'g1',claims:[{text:'作者报告基准有12项任务。',evidence_id:'e1',quote:'The authors report 12 benchmark tasks.'}]}]}))}});
}
function approve(request: PublicationReview): PublicationReview {
  return {...request,decision:'approve',reviewed_at:'2026-12-12T00:00:00Z',
    checks:{final_text:true,scope_and_omissions:true},
    claims:request.claims.map(row=>({...row,decision:'approve',reason:'核对全部分句、条件与反证边界，保留作者归因。',
      checks:Object.fromEntries(Object.keys(row.checks).map(key=>[key,true])) as typeof row.checks}))};
}

describe('publication requires explicit claim and final-text approval',()=>{
  it('prepares only a pending request and never flips the draft publishable flag',async()=>{
    const draft=await fixture(),prepared=preparePublication(draft,'2026-12-12','AI 小报测试预览');
    expect(prepared.review.decision).toBe('pending');expect(prepared.review.claims[0].decision).toBe('pending');
    expect(draft.publishable).toBe(false);
    expect(()=>stagePublication(draft,prepared.review)).toThrow(/approval|approve|批准/);
  });
  it('accepts explicit operator attestations but never labels them authenticated truth',async()=>{
    const draft=await fixture(),prepared=preparePublication(draft,'2026-12-12','AI 小报测试预览');
    const bundle=stagePublication(draft,approve(prepared.review));
    expect(bundle.receipt.source).toBe('operator_attestation_not_authenticated');
    expect(bundle.receipt.independent_confirmation).toBe(false);
    expect(bundle.markdown).not.toContain('核对全部分句');
    expect(bundle.markdown).not.toContain('The authors report');
    expect(()=>validateIssue(bundle.date,bundle.markdown,bundle.receipt)).not.toThrow();
  });
  it.each(['pending','revise','reject'] as const)('blocks %s claim even when final decision is approve',async decision=>{
    const draft=await fixture(),review=approve(preparePublication(draft,'2026-12-12','AI 小报').review);
    review.claims[0].decision=decision;
    expect(()=>stagePublication(draft,review)).toThrow();
  });
  it('requires every check and a reason; rejects missing, duplicated, or unknown claim IDs',async()=>{
    const draft=await fixture(),review=approve(preparePublication(draft,'2026-12-12','AI 小报').review);
    for(const broken of [ {...review,claims:[]}, {...review,claims:[...review.claims,...review.claims]},
      {...review,claims:[{...review.claims[0],claim_id:'0'.repeat(64)}]},
      {...review,claims:[{...review.claims[0],reason:''}]},
      {...review,claims:[{...review.claims[0],checks:{...review.claims[0].checks,counterevidence:false}}]},
      {...review,checks:{...review.checks,final_text:false}} ]) expect(()=>stagePublication(draft,broken)).toThrow();
  });
  it('invalidates approval on claim, evidence metadata, headline or issue date changes',async()=>{
    const draft=await fixture(),review=approve(preparePublication(draft,'2026-12-12','AI 小报').review);
    const changed=structuredClone(draft);changed.groups[0].claims[0].text='作者称基准包含12项任务。';
    expect(()=>stagePublication(changed,review)).toThrow(/stale|hash|变化/);
    const evidenceChanged=structuredClone(draft);evidenceChanged.groups[0].evidence[0].title='A changed title';
    expect(()=>stagePublication(evidenceChanged,review)).toThrow(/stale|hash|变化/);
    expect(()=>stagePublication(draft,{...review,title:'不同标题'})).toThrow();
    expect(()=>stagePublication(draft,{...review,issue_date:'2026-12-13'})).toThrow();
  });
  it('rejects forged certification fields and model source-support reports',async()=>{
    const draft=await fixture(),review=approve(preparePublication(draft,'2026-12-12','AI 小报').review);
    expect(()=>stagePublication(draft,{...review,fact_verified:true})).toThrow();
    expect(()=>stagePublication(draft,{...review,claims:[{...review.claims[0],fact_verified:true}]})).toThrow();
    expect(()=>stagePublication(draft,{publishable:false,reviews:[{verdict:'source_supported'}]})).toThrow();
  });
  it('blocks new or edited issues without a current receipt and rejects malformed receipts',async()=>{
    const draft=await fixture(),bundle=stagePublication(draft,approve(preparePublication(draft,'2026-12-12','AI 小报').review));
    expect(()=>validateIssue(bundle.date,bundle.markdown)).toThrow();
    expect(()=>validateIssue(bundle.date,bundle.markdown+'\nEdited',bundle.receipt)).toThrow(/hash|正文/);
    expect(()=>validateIssue(bundle.date,bundle.markdown,{...bundle.receipt,independent_confirmation:true})).toThrow();
    expect(()=>validateIssue(bundle.date,bundle.markdown,{...bundle.receipt,claims:[]})).toThrow();
    expect(()=>validateIssue('2026-02-30',bundle.markdown,bundle.receipt)).toThrow();
  });
  it('build gate rejects receipts missing any claim from the approved issue',async()=>{
    const draft=await fixture();draft.groups[0].claims.push({...draft.groups[0].claims[0],text:'作者称12项任务用于基准测试。'});
    const bundle=stagePublication(draft,approve(preparePublication(draft,'2026-12-12','AI 小报').review));
    expect(bundle.receipt.claims).toHaveLength(2);
    expect(()=>validateIssue(bundle.date,bundle.markdown,{...bundle.receipt,claims:bundle.receipt.claims.slice(0,1)})).toThrow(/claim|主张/);
  });
  it('grandfathers only the exact existing issue bytes, not its date or later edits',async()=>{
    const existing=await readFile('issues/2026-12-11.md','utf8');
    expect(()=>validateIssue('2026-12-11',existing)).not.toThrow();
    expect(()=>validateIssue('2026-12-11',existing+'\nchanged')).toThrow();
    expect(()=>validateIssue('2026-12-12',existing)).toThrow();
  });
  it('CLI labels previews pending and refuses duplicate approval JSON keys',async()=>{
    const root=await mkdtemp(path.join(os.tmpdir(),'publication-cli-'));
    try {
      const draft=await fixture(),input=path.join(root,'draft.json');await writeFile(input,JSON.stringify(draft));
      await runPublicationCli(['--mode','prepare','--input',input,'--date','2026-12-12','--title','AI 小报','--output','.audit-data/preview'],root);
      expect(await readFile(path.join(root,'.audit-data/preview/publication-preview.md'),'utf8')).toContain('待审核预览，不可发布');
      const review=approve(preparePublication(draft,'2026-12-12','AI 小报').review),filename=path.join(root,'review.json');
      await writeFile(filename,JSON.stringify(review).replace('"decision":"approve"','"decision":"reject","decision":"approve"'));
      await expect(runPublicationCli(['--mode','stage','--input',input,'--review',filename],root)).rejects.toThrow(/Duplicate/);
      await expect(runPublicationCli(['--mode','prepare','--mode','stage'],root)).rejects.toThrow();
    } finally {await rm(root,{recursive:true,force:true});}
  });
  it('writes approved bundles only to private directories and refuses concurrent writers',async()=>{
    const root=await mkdtemp(path.join(os.tmpdir(),'publication-test-'));
    try {
      const draft=await fixture(),bundle=stagePublication(draft,approve(preparePublication(draft,'2026-12-12','AI 小报').review));
      await expect(writePublication(bundle,'issues',root)).rejects.toThrow();
      await mkdir(path.join(root,'.audit-data/out/.publication.lock'),{recursive:true});
      await expect(writePublication(bundle,'.audit-data/out',root)).rejects.toThrow(/lock/);
      await rm(path.join(root,'.audit-data/out/.publication.lock'),{recursive:true});
      await writePublication(bundle,'.audit-data/out',root);
      expect(await readFile(path.join(root,'.audit-data/out/2026-12-12.md'),'utf8')).toBe(bundle.markdown);
    } finally {await rm(root,{recursive:true,force:true});}
  });
});
