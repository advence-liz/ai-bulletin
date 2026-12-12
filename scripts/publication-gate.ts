/** Editorial approval gate. Operator attestations are not authenticated identity or factual certification. */
import { createHash } from 'node:crypto';
import { lstatSync, readFileSync, readdirSync } from 'node:fs';
import { mkdir, rm } from 'node:fs/promises';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { auditDirectory, atomicFile, escapeMarkdown, readPack, strictJson, validateDraft, type Draft } from './draft-editorial.ts';
import { claimPackets } from './fact-review.ts';
import { renderReviewWorkspace } from './review-workspace.ts';

const POLICY = 'operator-publication-gate-v1';
const CLAIM_CHECKS = ['source_support', 'attribution', 'numbers_conditions', 'time_version', 'counterevidence'] as const;
const FINAL_CHECKS = ['final_text', 'scope_and_omissions'] as const;
type Decision = 'pending' | 'approve' | 'revise' | 'reject';
type Checks = Record<typeof CLAIM_CHECKS[number], boolean>;
interface ClaimReview { claim_id: string; decision: Decision; reason: string; checks: Checks }
export interface PublicationReview {
  schema_version: 1; policy: string; issue_date: string; title: string; draft_sha256: string; content_sha256: string;
  decision: Decision; reviewed_at: string | null; checks: Record<typeof FINAL_CHECKS[number], boolean>; claims: ClaimReview[];
}
export interface PublicationReceipt {
  schema_version: 1; policy: string; issue_date: string; draft_sha256: string; content_sha256: string;
  source: 'operator_attestation_not_authenticated'; independent_confirmation: false; approval_scope: 'editorial_release_only';
  decision: 'approve'; reviewed_at: string; checks: Record<typeof FINAL_CHECKS[number], boolean>;
  claims: {claim_id: string; decision: 'approve'; checks: Checks}[];
}
export interface PublicationBundle {date: string; markdown: string; receipt: PublicationReceipt}
const hash = (text: string) => createHash('sha256').update(text, 'utf8').digest('hex');
function object(value: unknown): Record<string, unknown> {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('Expected approval object');
  return value as Record<string, unknown>;
}
function exact(value: Record<string, unknown>, keys: string[]): void {
  if (Object.keys(value).sort().join() !== [...keys].sort().join()) throw new Error('Missing or unknown approval fields');
}
function digest(value: unknown): asserts value is string {
  if (typeof value !== 'string' || !/^[a-f0-9]{64}$/.test(value)) throw new Error('Invalid hash/claim ID');
}
function issueDate(value: unknown): asserts value is string {
  if (typeof value !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(value) ||
      !Number.isFinite(Date.parse(value)) || new Date(value).toISOString().slice(0,10) !== value) throw new Error('Invalid issue date');
}
function timestamp(value: unknown): asserts value is string {
  if (typeof value !== 'string' || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,3})?(?:Z|\+00:00)$/.test(value) ||
      !Number.isFinite(Date.parse(value)) || new Date(value).toISOString().slice(0,10) !== value.slice(0,10)) throw new Error('Invalid UTC review time');
}
function titleText(value: unknown): asserts value is string {
  if (typeof value !== 'string' || !value.trim() || value.length > 120 || /[\u0000-\u001f\u007f]/u.test(value)) throw new Error('Invalid issue title');
}
function approvedChecks(value: unknown, names: readonly string[]): void {
  const checks=object(value);exact(checks,[...names]);
  if (names.some(key=>checks[key] !== true)) throw new Error('All editorial checks require explicit approval');
}
function draftHash(draft: Draft): string {
  // Bind the frozen material, not model/run timestamps or private error text. Publication exposes omission counts only.
  return hash(JSON.stringify({policy:POLICY,groups:draft.groups,scope:draft.scope,
    failures:draft.failures.map(({group_id,source})=>({group_id,source})),skipped:draft.skipped.map(({group_id,source})=>({group_id,source}))}));
}
function renderIssue(draft: Draft, date: string, title: string): string {
  const packets=claimPackets(draft);let claimIndex=0;
  const lines=[`# ${escapeMarkdown(title)} · ${date}`, '',
    '**来源边界：以下仅为作者摘要或发行说明中的归属陈述，未独立实测或复现，不代表全行业覆盖。**', '',
    `本期保留 ${draft.failures.length} 项取证失败、${draft.skipped.length} 项跳过记录；缺失材料不解释为没有更新。`, ''];
  for (const group of draft.groups) {
    if (!group.claims.length) continue;
    lines.push(`## ${escapeMarkdown(group.evidence[0].title)}`, '');
    for (const claim of group.claims) lines.push(`<!-- ai-bulletin-claim:${packets[claimIndex++].claim_id} -->`, '', escapeMarkdown(claim.text), '');
    for (const evidence of group.evidence) {
      // URLs are canonical pinned URLs admitted by validateDraft; keep brackets escaped even if future adapters expand.
      const url=evidence.url.replace(/[<>"'()\\\[\]`]/g,char=>`%${char.charCodeAt(0).toString(16).toUpperCase()}`);
      lines.push(`- 来源：[${escapeMarkdown(evidence.title)}](<${url}>)；${escapeMarkdown(evidence.coverage)} / ${escapeMarkdown(evidence.evidence_type)}`,
        `- 来源时间：${escapeMarkdown(evidence.published)}；口径：${escapeMarkdown(evidence.date_basis)}；版本：${escapeMarkdown(evidence.version_id ?? '未提供')}`);
      if (evidence.first_submitted) lines.push(`- 首次提交：${escapeMarkdown(evidence.first_submitted)}`);
      if (evidence.version_submitted) lines.push(`- 版本提交：${escapeMarkdown(evidence.version_submitted)}`);
    }
    lines.push('');
  }
  lines.push('## 编辑说明', '', '本期经过操作方逐项编辑批准；批准记录不认证审核者身份，也不是独立事实真实性证明。后续更正须修改正文并重新审核，不能沿用旧正文批准。', '');
  return lines.join('\n');
}
export function preparePublication(draft: Draft, date: string, title: string): {markdown: string; review: PublicationReview} {
  validateDraft(draft);issueDate(date);titleText(title);
  const packets=claimPackets(draft);
  if (!packets.length || new Set(packets.map(row=>row.claim_id)).size !== packets.length) throw new Error('Nonempty unique claims required for publication');
  const markdown=renderIssue(draft,date,title);
  return {markdown,review:{schema_version:1,policy:POLICY,issue_date:date,title,draft_sha256:draftHash(draft),content_sha256:hash(markdown),
    decision:'pending',reviewed_at:null,checks:{final_text:false,scope_and_omissions:false},
    claims:packets.map(packet=>({claim_id:packet.claim_id,decision:'pending',reason:'',checks:Object.fromEntries(CLAIM_CHECKS.map(key=>[key,false])) as Checks}))}};
}
function validateReview(input: unknown): asserts input is PublicationReview {
  const review=object(input);
  exact(review,['schema_version','policy','issue_date','title','draft_sha256','content_sha256','decision','reviewed_at','checks','claims']);
  const decision=(value: unknown) => typeof value === 'string' && ['pending','approve','revise','reject'].includes(value);
  const checks=(value: unknown,names: readonly string[]) => {
    const row=object(value);exact(row,[...names]);
    if (names.some(key=>typeof row[key] !== 'boolean')) throw new Error('Review checks must be boolean');
  };
  if (review.schema_version !== 1 || review.policy !== POLICY || !decision(review.decision)) throw new Error('Invalid review policy/decision');
  issueDate(review.issue_date);titleText(review.title);digest(review.draft_sha256);digest(review.content_sha256);
  if (review.reviewed_at !== null) timestamp(review.reviewed_at);
  checks(review.checks,FINAL_CHECKS);
  if (!Array.isArray(review.claims) || review.claims.length > 18) throw new Error('Invalid review claim list');
  const ids=new Set<string>();
  for (const item of review.claims) {
    const row=object(item);exact(row,['claim_id','decision','reason','checks']);digest(row.claim_id);
    if (ids.has(row.claim_id) || !decision(row.decision) || typeof row.reason !== 'string' || row.reason.length > 1000 ||
        /[\u0000-\u001f\u007f]/u.test(row.reason)) throw new Error('Invalid/duplicate claim review');
    ids.add(row.claim_id);checks(row.checks,CLAIM_CHECKS);
  }
}
export function inspectPublication(draft: Draft, input: unknown) {
  validateReview(input);
  const prepared=preparePublication(draft,input.issue_date,input.title),current=new Set(prepared.review.claims.map(row=>row.claim_id));
  const recorded=new Set(input.claims.map(row=>row.claim_id));
  const missing_claim_ids=[...current].filter(id=>!recorded.has(id)),retired_claim_ids=[...recorded].filter(id=>!current.has(id));
  const binding_current=prepared.review.draft_sha256===input.draft_sha256 && prepared.review.content_sha256===input.content_sha256;
  const blocking_claim_ids=[...new Set([...missing_claim_ids,...input.claims.filter(row=>row.decision!=='approve' ||
    !row.reason.trim() || CLAIM_CHECKS.some(key=>!row.checks[key]) || !current.has(row.claim_id)).map(row=>row.claim_id)])];
  const global_blockers=[];
  if (!binding_current) global_blockers.push('draft_or_final_text_changed');
  if (input.decision!=='approve') global_blockers.push('final_decision_not_approve');
  if (FINAL_CHECKS.some(key=>!input.checks[key])) global_blockers.push('final_checks_incomplete');
  if (!input.reviewed_at) global_blockers.push('review_time_missing');
  if (missing_claim_ids.length || retired_claim_ids.length) global_blockers.push('claim_set_changed');
  const ready_to_stage=!blocking_claim_ids.length && !global_blockers.length;
  // Share the authoritative release validator; inspection itself never grants or writes approval.
  if (ready_to_stage) stagePublication(draft,input);
  const state=!binding_current ? 'stale' : input.decision==='reject' || input.claims.some(row=>row.decision==='reject') ? 'rejected' :
    input.decision==='revise' || input.claims.some(row=>row.decision==='revise') ? 'changes_requested' : ready_to_stage ? 'ready_to_stage' : 'pending';
  return {state,ready_to_stage,binding_current,current_claims:current.size,
    counts:Object.fromEntries(['pending','approve','revise','reject'].map(status=>[status,input.claims.filter(row=>row.decision===status).length])),
    global_blockers,blocking_claim_ids,missing_claim_ids,retired_claim_ids,
    scope:'Diagnostic only; not permission to publish, authenticated identity or factual certification; zero model calls'};
}
export function stagePublication(draft: Draft, input: unknown): PublicationBundle {
  validateReview(input);
  const review=input;
  if (review.decision !== 'approve') throw new Error('Explicit final editorial approval required');
  timestamp(review.reviewed_at);
  const prepared=preparePublication(draft,review.issue_date,review.title);
  if (prepared.review.draft_sha256 !== review.draft_sha256 || prepared.review.content_sha256 !== review.content_sha256) throw new Error('Stale approval hash: draft/evidence or final text changed');
  approvedChecks(review.checks,FINAL_CHECKS);
  if (!Array.isArray(review.claims) || review.claims.length !== prepared.review.claims.length) throw new Error('Exactly one approval per claim required');
  const ids=new Set(prepared.review.claims.map(row=>row.claim_id));
  const claims=review.claims.map(item=>{
    const row=object(item);exact(row,['claim_id','decision','reason','checks']);digest(row.claim_id);
    if (!ids.delete(row.claim_id) || row.decision !== 'approve' || typeof row.reason !== 'string' || !row.reason.trim() ||
        row.reason.length > 1000 || /[\u0000-\u001f\u007f]/u.test(row.reason)) throw new Error('Claim approval/reason missing, duplicate, rejected or unknown');
    approvedChecks(row.checks,CLAIM_CHECKS);
    return {claim_id:row.claim_id,decision:'approve' as const,checks:row.checks as Checks};
  });
  const receipt: PublicationReceipt={schema_version:1,policy:POLICY,issue_date:review.issue_date,draft_sha256:review.draft_sha256,
    content_sha256:review.content_sha256,source:'operator_attestation_not_authenticated',independent_confirmation:false,
    approval_scope:'editorial_release_only',decision:'approve',reviewed_at:review.reviewed_at,
    checks:review.checks as PublicationReceipt['checks'],claims};
  return {date:review.issue_date,markdown:prepared.markdown,receipt};
}
export function validateIssue(date: string, markdown: string, input?: unknown): 'approved' | 'frozen_legacy' {
  issueDate(date);
  if (typeof markdown !== 'string' || !markdown.trim() || Buffer.byteLength(markdown,'utf8') > 2*1024*1024) throw new Error('Invalid issue content');
  // The already approved first issue predates this schema. Its DATE ALONE never bypasses the gate.
  if (input === undefined && date === '2026-12-11' && hash(markdown) === '32d0769f56837013f625544d79e49b3a146a96496333290db060a716fd2e1251') return 'frozen_legacy';
  if (input === undefined) throw new Error('Issue requires current editorial approval receipt');
  const receipt=object(input);
  exact(receipt,['schema_version','policy','issue_date','draft_sha256','content_sha256','source','independent_confirmation','approval_scope','decision','reviewed_at','checks','claims']);
  if (receipt.schema_version !== 1 || receipt.policy !== POLICY || receipt.issue_date !== date || receipt.decision !== 'approve' ||
      receipt.source !== 'operator_attestation_not_authenticated' || receipt.independent_confirmation !== false ||
      receipt.approval_scope !== 'editorial_release_only') throw new Error('Invalid editorial receipt scope/status');
  digest(receipt.draft_sha256);digest(receipt.content_sha256);timestamp(receipt.reviewed_at);
  if (receipt.content_sha256 !== hash(markdown)) throw new Error('Issue content hash changed; new approval required');
  approvedChecks(receipt.checks,FINAL_CHECKS);
  if (!Array.isArray(receipt.claims) || !receipt.claims.length || receipt.claims.length > 18) throw new Error('Invalid receipt claim approvals');
  const ids=new Set<string>();
  for (const item of receipt.claims) {
    const row=object(item);exact(row,['claim_id','decision','checks']);digest(row.claim_id);
    if (ids.has(row.claim_id) || row.decision !== 'approve') throw new Error('Invalid/duplicate receipt claim');
    ids.add(row.claim_id);approvedChecks(row.checks,CLAIM_CHECKS);
  }
  const bodyClaims=Array.from(markdown.matchAll(/^<!-- ai-bulletin-claim:([a-f0-9]{64}) -->$/gm),match=>match[1]);
  if (bodyClaims.length !== ids.size || new Set(bodyClaims).size !== bodyClaims.length || bodyClaims.some(id=>!ids.has(id))) {
    throw new Error('Receipt must approve every unique claim marker in the issue');
  }
  return 'approved';
}
function readRegularFile(filename: string): string {
  const stat=lstatSync(filename);
  if (!stat.isFile() || stat.isSymbolicLink() || stat.size > 2*1024*1024) throw new Error('Invalid publication file');
  return readFileSync(filename,'utf8');
}
function readJsonFile(filename: string): unknown {
  return strictJson(readRegularFile(filename));
}
export const PRODUCTS_MODELS_REPORT = 'ai-products-models';
export function checkReports(root=process.cwd()): {date: string; markdown: string}[] {
  const directory=path.join(root,'reports');
  let stat;
  try {stat=lstatSync(directory);} catch (error) {
    if ((error as NodeJS.ErrnoException).code === 'ENOENT') return [];
    throw error;
  }
  if (!stat.isDirectory() || stat.isSymbolicLink()) throw new Error('Reports directory must be real');
  const reports=[];
  for (const date of readdirSync(directory)) {
    issueDate(date);
    const folder=path.join(directory,date),folderStat=lstatSync(folder);
    if (!folderStat.isDirectory() || folderStat.isSymbolicLink()) throw new Error('Report date directory must be real');
    const markdownName=`${PRODUCTS_MODELS_REPORT}.md`,receiptName=`${PRODUCTS_MODELS_REPORT}.review.json`;
    const names=readdirSync(folder);
    if (names.some(name=>name !== markdownName && name !== receiptName)) throw new Error('Unknown report file or directory');
    // Reports never inherit the daily frozen-legacy exception: the companion is mandatory.
    if (names.length !== 2 || !names.includes(markdownName) || !names.includes(receiptName)) throw new Error('Report requires markdown and companion approval receipt; no orphans');
    const markdown=readRegularFile(path.join(folder,markdownName)),receipt=readJsonFile(path.join(folder,receiptName));
    validateIssue(date,markdown,receipt);reports.push({date,markdown});
  }
  return reports;
}
export function checkIssues(root=process.cwd()): {date: string; markdown: string}[] {
  const directory=path.join(root,'issues');
  if (!lstatSync(directory).isDirectory() || lstatSync(directory).isSymbolicLink()) throw new Error('Issues directory must be real');
  const names=readdirSync(directory), issues=[];
  for (const name of names) {
    if (name.endsWith('.review.json') && !names.includes(name.replace('.review.json','.md'))) throw new Error('Orphan publication receipt');
    if (!name.endsWith('.md')) continue;
    const date=name.slice(0,-3);issueDate(date);
    const filename=path.join(directory,name),stat=lstatSync(filename);
    if (!stat.isFile() || stat.isSymbolicLink() || stat.size > 2*1024*1024) throw new Error('Invalid issue file');
    const markdown=readFileSync(filename,'utf8'),receiptName=`${date}.review.json`;
    const receipt=names.includes(receiptName) ? readJsonFile(path.join(directory,receiptName)) : undefined;
    validateIssue(date,markdown,receipt);issues.push({date,markdown});
  }
  return issues;
}
async function lockedWrite(output: string, root: string, files: Record<string,string>): Promise<void> {
  const directory=await auditDirectory(output,root),lock=path.join(directory,'.publication.lock');
  try {await mkdir(lock);} catch {throw new Error('Publication output lock held; operator inspection required');}
  try {
    const missing: [string,string][]=[];
    // Preflight the whole bundle before writing anything; never erase operator work or older approved revisions.
    for (const [name,content] of Object.entries(files)) {
      const filename=path.join(directory,name);
      try {
        const stat=lstatSync(filename);
        if (!stat.isFile() || stat.isSymbolicLink() || stat.size > 2*1024*1024) throw new Error('Invalid existing review/output file');
        if (!readFileSync(filename).equals(Buffer.from(content,'utf8'))) throw new Error('Refuse to overwrite existing review/output; use a fresh directory for revisions');
      } catch (error) {
        if ((error as NodeJS.ErrnoException).code !== 'ENOENT') throw error;
        missing.push([filename,content]);
      }
    }
    for (const [filename,content] of missing) await atomicFile(filename,content);
  }
  finally {await rm(lock,{recursive:true,force:true});}
}
export async function writePublication(bundle: PublicationBundle, output='.audit-data/publication', root=process.cwd()): Promise<void> {
  validateIssue(bundle.date,bundle.markdown,bundle.receipt);
  await lockedWrite(output,root,{[`${bundle.date}.md`]:bundle.markdown,[`${bundle.date}.review.json`]:JSON.stringify(bundle.receipt,null,2)+'\n'});
}
export async function runPublicationCli(argv: string[], root=process.cwd()): Promise<void> {
  const args: Record<string,string>={};
  for (let i=0;i<argv.length;i+=2) {
    if (!['--mode','--input','--review','--date','--title','--output'].includes(argv[i]) || !argv[i+1] || Object.hasOwn(args,argv[i])) throw new Error('Invalid publication arguments');
    args[argv[i]]=argv[i+1];
  }
  if (args['--mode'] === 'check') {
    if (Object.keys(args).length !== 1) throw new Error('Check mode takes no input/output flags');
    console.log(`Publication gate: ${checkIssues(root).length} issue(s) validated; ${checkReports(root).length} report(s) validated; zero model calls`);return;
  }
  if (!['prepare','stage','inspect'].includes(args['--mode']) || !args['--input']) throw new Error('mode prepare|stage|inspect|check required');
  const draft=strictJson(await readPack(args['--input'])) as Draft;
  if (args['--mode']==='inspect') {
    if (!args['--review'] || args['--date'] || args['--title'] || args['--output']) throw new Error('Inspect requires input/review only; it writes nothing');
    console.log(JSON.stringify(inspectPublication(draft,strictJson(await readPack(args['--review']))),null,2));return;
  }
  const output=args['--output'] ?? '.audit-data/publication';
  if (args['--mode'] === 'prepare') {
    if (!args['--date'] || !args['--title'] || args['--review']) throw new Error('Prepare requires date/title; no review');
    const prepared=preparePublication(draft,args['--date'],args['--title']);
    await lockedWrite(output,root,{'publication-preview.md':'**待审核预览，不可发布；以下正文须整篇另行批准。**\n\n'+prepared.markdown,'publication-review.json':JSON.stringify(prepared.review,null,2)+'\n',
      'publication-workspace.md':renderReviewWorkspace(draft,prepared.review)});
    console.log('Pending publication review prepared; no issue written; zero model calls');
  } else {
    if (!args['--review'] || args['--date'] || args['--title']) throw new Error('Stage requires review; date/title come from hash-bound approval');
    const review=strictJson(await readPack(args['--review']));
    await writePublication(stagePublication(draft,review),output,root);
    console.log('Approved editorial bundle staged privately; no public issue written; zero model calls');
  }
}
if (process.argv[1] && import.meta.url === pathToFileURL(path.resolve(process.argv[1])).href) runPublicationCli(process.argv.slice(2)).catch(error=>{
  console.error(`Publication gate error: ${(error as Error).message}`);process.exitCode=1;
});
