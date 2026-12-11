import { describe, it, expect, vi } from 'vitest';
import { mkdtemp, mkdir, readFile, rm } from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { ModelResponseError } from '../../vendor/agents-radar/src/providers/openai-compatible.ts';
import { generateDraft } from '../draft-editorial.ts';
import { createHash } from 'node:crypto';
import { reviewDraft, claimPackets, writeReview } from '../fact-review.ts';

const text = 'The authors report 12 benchmark tasks. The experiment requires calibration data.';
const hash = (value: string) => createHash('sha256').update(value).digest('hex');
async function draft(claimText = '作者报告基准包含12项任务。') {
  return generateDraft(JSON.stringify({ schema_version:1,publishable:false,
    candidate_run:{run_id:'fixture',generated_at:'2026-12-12T00:00:00Z'}, failures:[],skipped:[],
    evidence:[{id:'e1',group_id:'g1',source:'arxiv-cs-ai',title:'Benchmark',url:'https://arxiv.org/abs/2612.12345v1',
      text,sha256:hash(text),evidence_type:'author_abstract',coverage:'abstract_only',source_id:'oai:arXiv.org:2612.12345v1',
      version_id:'2612.12345v1',announce_type:'new',date_basis:'announcement',published:'2026-12-11T05:00:00Z'}]}),
    {provider:{call:vi.fn().mockResolvedValue(JSON.stringify({groups:[{group_id:'g1',claims:[{text:claimText,evidence_id:'e1',quote:'The authors report 12 benchmark tasks.'}]}]}))}});
}
function provider(id: string, verdict='source_supported') {
  return {callWithUsage:vi.fn().mockResolvedValue({content:JSON.stringify({reviews:[{claim_id:id,verdict,reason:'作者摘要支持任务数，但没有独立验证。',quote:'The authors report 12 benchmark tasks.'}]}),
    model:'deepseek-flash',usage:{prompt_tokens:200,completion_tokens:100,total_tokens:300,prompt_cache_hit_tokens:0,prompt_cache_miss_tokens:200}})};
}


describe('fact review is source support, never factual certification',()=>{
  it('rules mode consumes zero model calls and keeps every claim pending',async()=>{
    const d=await draft();const p=provider('unused');
    const report=await reviewDraft(d,{provider:p});
    expect(p.callWithUsage).not.toHaveBeenCalled();expect(report.publishable).toBe(false);
    expect(report.reviews[0].verdict).toBe('unresolved');expect(report.reviews[0].review_status).toBe('needs_operator_review');
    expect(report.reviews[0].independent_confirmation).toBe(false);
  });
  it('claim IDs ignore generated timestamp but change with the claim or evidence',async()=>{
    const d=await draft();const first=claimPackets(d)[0];
    expect(claimPackets({...d,generated_at:'2026-12-13T00:00:00Z'})[0].claim_id).toBe(first.claim_id);
    expect(claimPackets(await draft('作者称有12项基准任务。'))[0].claim_id).not.toBe(first.claim_id);
  });
  it('model support remains pending and repeat input reuses durable results without a call',async()=>{
    const root=await mkdtemp(path.join(os.tmpdir(),'fact-test-'));
    try{
      const d=await draft();const p=provider(claimPackets(d)[0].claim_id);
      const options={mode:'model' as const,provider:p,root,ledgerDir:'.audit-data/fact-cache',now:'2026-12-12T00:00:00Z'};
      const first=await reviewDraft(d,options),second=await reviewDraft({...d,generated_at:'2026-12-12T01:00:00Z'},options);
      expect(p.callWithUsage).toHaveBeenCalledTimes(1);expect(first.reviews[0].verdict).toBe('source_supported');
      expect(first.reviews[0].review_status).toBe('needs_operator_review');expect(second.model_calls).toBe(0);
      const ledger=JSON.parse(await readFile(path.join(root,'.audit-data/fact-cache/review-cache.json'),'utf8'));
      expect(Object.values(ledger.entries)[0]).toMatchObject({status:'done',usage:{total_tokens:300},amount:null});
    }finally{await rm(root,{recursive:true,force:true});}
  });
  it('reviews only changed/new claims instead of rechecking cached claims',async()=>{
    const root=await mkdtemp(path.join(os.tmpdir(),'fact-test-'));
    try{
      const first=await draft();const firstId=claimPackets(first)[0].claim_id;
      await reviewDraft(first,{mode:'model',provider:provider(firstId),root,now:'2026-12-12T00:00:00Z'});
      const group=first.groups[0];
      const second={...first,groups:[group,{...group,group_id:'g2',
        evidence:group.evidence.map(row=>({...row,id:'e2',group_id:'g2'})),
        claims:group.claims.map(claim=>({...claim,evidence_id:'e2'}))}]};
      const secondId=claimPackets(second)[1].claim_id,p=provider(secondId);
      const report=await reviewDraft(second,{mode:'model',provider:p,root,now:'2026-12-12T01:00:00Z'});
      expect(report.reviews).toHaveLength(2);expect(p.callWithUsage).toHaveBeenCalledTimes(1);
      expect(p.callWithUsage.mock.calls[0][0]).not.toContain(firstId);
    }finally{await rm(root,{recursive:true,force:true});}
  });
  it('invalid verdicts and invented support quotes are rejected and do not auto-retry',async()=>{
    for(const bad of ['fact_verified','bad_quote']){
      const root=await mkdtemp(path.join(os.tmpdir(),'fact-test-'));
      try{
        const d=await draft();const id=claimPackets(d)[0].claim_id;
        const p=provider(id,bad==='fact_verified'?bad:'source_supported');
        if(bad==='bad_quote')p.callWithUsage.mockResolvedValueOnce({...await p.callWithUsage(),content:JSON.stringify({reviews:[{claim_id:id,verdict:'source_supported',reason:'理由',quote:'A fabricated quote that is not in the evidence.'}]})});
        p.callWithUsage.mockClear();
        const opts={mode:'model' as const,provider:p,root,ledgerDir:'.audit-data/fact-cache',now:'2026-12-12T00:00:00Z'};
        await expect(reviewDraft(d,opts)).rejects.toThrow();
        await expect(reviewDraft(d,opts)).rejects.toThrow(/operator|failed|pending/i);
        expect(p.callWithUsage).toHaveBeenCalledTimes(1);
      }finally{await rm(root,{recursive:true,force:true});}
    }
  });
  it('provider errors cannot echo credential payloads and stay failed',async()=>{
    const root=await mkdtemp(path.join(os.tmpdir(),'fact-test-'));
    try{
      const d=await draft();const p=provider(claimPackets(d)[0].claim_id);
      p.callWithUsage.mockRejectedValueOnce(new Error('sensitive-credential-payload'));
      await expect(reviewDraft(d,{mode:'model',provider:p,root,now:'2026-12-12T00:00:00Z'})).rejects.not.toThrow(/sensitive-credential/);
      expect(p.callWithUsage).toHaveBeenCalledTimes(1);
    }finally{await rm(root,{recursive:true,force:true});}
  });
  it('daily local request budget includes prior attempts',async()=>{
    const root=await mkdtemp(path.join(os.tmpdir(),'fact-test-'));
    try{
      const first=await draft();await reviewDraft(first,{mode:'model',provider:provider(claimPackets(first)[0].claim_id),root,maxDailyCalls:1,now:'2026-12-12T00:00:00Z'});
      const second=await draft('作者称基准有12项任务。');const p=provider(claimPackets(second)[0].claim_id);
      await expect(reviewDraft(second,{mode:'model',provider:p,root,maxDailyCalls:1,now:'2026-12-12T01:00:00Z'})).rejects.toThrow(/budget/i);
      expect(p.callWithUsage).not.toHaveBeenCalled();
    }finally{await rm(root,{recursive:true,force:true});}
  });
  it('operator-supplied decisions are hash-bound attestations, not authenticated truth',async()=>{
    const d=await draft(),id=claimPackets(d)[0].claim_id;
    const result=await reviewDraft(d,{decisions:{[id]:{verdict:'partial_support',reason:'校准条件还需核查。'}}});
    expect(result.reviews[0].review_source).toBe('operator_supplied_not_authenticated');
    expect(result.publishable).toBe(false);expect(result.reviews[0].independent_confirmation).toBe(false);
    await expect(reviewDraft(d,{decisions:{wrong:{verdict:'source_supported',reason:'错误ID'}}})).rejects.toThrow();
  });
  it('rejects duplicate model JSON keys and unknown operator certification fields',async()=>{
    const d=await draft(),id=claimPackets(d)[0].claim_id;
    await expect(reviewDraft(d,{decisions:{[id]:{verdict:'source_supported',reason:'说明',fact_verified:true} as never}})).rejects.toThrow();
    const root=await mkdtemp(path.join(os.tmpdir(),'fact-test-'));
    try{
      const p=provider(id);const reply=await p.callWithUsage();p.callWithUsage.mockClear();
      p.callWithUsage.mockResolvedValueOnce({...reply,content:reply.content.replace('{"reviews":','{"reviews":[],"reviews":')});
      await expect(reviewDraft(d,{mode:'model',provider:p,root,now:'2026-12-12T00:00:00Z'})).rejects.toThrow();
      expect(p.callWithUsage).toHaveBeenCalledTimes(1);
    }finally{await rm(root,{recursive:true,force:true});}
  });
  it('budget rejection happens before provider use',async()=>{
    const d=await draft();const p=provider('unused');
    await expect(reviewDraft(d,{mode:'model',provider:p,maxPromptChars:1})).rejects.toThrow(/budget|prompt/i);
    expect(p.callWithUsage).not.toHaveBeenCalled();
  });
  it('refuses concurrent output writers without stealing their lock',async()=>{
    const root=await mkdtemp(path.join(os.tmpdir(),'fact-test-'));
    try{
      const report=await reviewDraft(await draft());
      const lock=path.join(root,'.audit-data/fact-review/.fact-review.lock');
      await mkdir(lock,{recursive:true});
      await expect(writeReview(report,'.audit-data/fact-review',root)).rejects.toThrow(/lock/i);
      await expect(readFile(path.join(root,'.audit-data/fact-review/fact-review.json'))).rejects.toThrow();
      await rm(lock,{recursive:true});
      await writeReview(report,'.audit-data/fact-review',root);
      expect(JSON.parse(await readFile(path.join(root,'.audit-data/fact-review/fact-review.json'),'utf8')).publishable).toBe(false);
    }finally{await rm(root,{recursive:true,force:true});}
  });

  it('retains measured usage when rejected model output is incomplete',async()=>{
    const root=await mkdtemp(path.join(os.tmpdir(),'fact-test-'));
    try{
      const d=await draft(),p=provider(claimPackets(d)[0].claim_id);
      p.callWithUsage.mockRejectedValueOnce(new ModelResponseError('Incomplete model response','reported-model',
        {prompt_tokens:100,completion_tokens:2500,total_tokens:2600,prompt_cache_hit_tokens:null,prompt_cache_miss_tokens:null}));
      await expect(reviewDraft(d,{mode:'model',provider:p,root})).rejects.toThrow(/operator inspection/);
      const ledger=JSON.parse(await readFile(path.join(root,'.audit-data/fact-cache/review-cache.json'),'utf8'));
      expect(Object.values(ledger.entries)[0]).toMatchObject({status:'failed',returned_model:'reported-model',usage:{total_tokens:2600},amount:null});
      expect(p.callWithUsage).toHaveBeenCalledTimes(1);
    }finally{await rm(root,{recursive:true,force:true});}
  });

});
