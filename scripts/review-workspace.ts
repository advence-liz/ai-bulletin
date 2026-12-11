/** Private human reading packet only. Never part of the public issue or receipt. */
import type { Draft } from './draft-editorial.ts';
import { escapeMarkdown, markdownLink } from './draft-editorial.ts';
import type { PublicationReview } from './publication-gate.ts';
import { claimPackets } from './fact-review.ts';

const quoteBlock = (text: string) => text.split(/\r?\n/).map(line=>'> '+escapeMarkdown(line)).join('\n');
export function renderReviewWorkspace(draft: Draft, review: PublicationReview): string {
  const packets=claimPackets(draft);
  const lines=['# 人工审核工作包（不可发布）', '',
    '**先逐条阅读引文与完整冻结材料，再填写审核 JSON；本页不批准稿件，也不认证现实事实。**', '',
    `- 拟刊日期：${review.issue_date}；标题：${escapeMarkdown(review.title)}`,
    `- 草稿指纹：\`${review.draft_sha256}\`；最终正文指纹：\`${review.content_sha256}\``,
    `- ${packets.length} 条主张；${draft.failures.length} 项取证失败；${draft.skipped.length} 项跳过。`, '',
    '| 核查字段 | 要回答的问题 |', '|---|---|',
    '| source_support | 所有分句是否被原源支持，是否只支持其中一部分？ |',
    '| attribution | 是作者／出版方自述还是独立证实？归因和主语是否准确？ |',
    '| numbers_conditions | 数字、单位、分母、比较对象及适用条件是否一致？ |',
    '| time_version | 公告、首次提交和版本提交是否分别解释？ |',
    '| counterevidence | 是否寻找反证、限制与失败案例，并明确未找到／未覆盖范围？ |', '',
    '决策可选 pending / approve / revise / reject；每条还要填写理由。整篇另核 final_text 与 scope_and_omissions。',
    '这是 prepare 时的材料快照，不同步后续 JSON 状态；当前记录请用 inspect 诊断。',
    '审核记录不含身份认证。需要改稿时使用新目录重新 prepare，不改 hash 来延用旧批准。', ''];
  for (const [index,packet] of packets.entries()) {
    const evidence=draft.groups.find(group=>group.group_id===packet.group_id)!.evidence.find(row=>row.id===packet.evidence_id)!;
    lines.push(`## 主张 ${index+1}：仍待人工审核`, '', `claim_id：\`${packet.claim_id}\``, '', escapeMarkdown(packet.text), '',
      '### 该主张绑定的精确引文', '',quoteBlock(packet.quote), '',
      `- 原源：[${escapeMarkdown(evidence.title)}](<${markdownLink(evidence.url)}>)`,
      `- 覆盖：${evidence.coverage} / ${evidence.evidence_type}；完整冻结材料见下方证据 ${escapeMarkdown(evidence.id)}。`,
      `- 来源时间：${escapeMarkdown(evidence.published)}；口径：${escapeMarkdown(evidence.date_basis)}`,
      `- 版本：${escapeMarkdown(evidence.version_id ?? '未提供')}；公告类型：${escapeMarkdown(evidence.announce_type ?? '未提供')}`);
    if (evidence.first_submitted) lines.push(`- 首次提交：${escapeMarkdown(evidence.first_submitted)}`);
    if (evidence.version_submitted) lines.push(`- 版本提交：${escapeMarkdown(evidence.version_submitted)}`);
    lines.push('');
  }
  lines.push('## 完整冻结材料：只到已有证据范围，不是完整论文或独立实验', '');
  for (const group of draft.groups) for (const evidence of group.evidence) {
    lines.push(`### 证据 ${escapeMarkdown(evidence.id)}：${escapeMarkdown(evidence.title)}`, '',
      `SHA-256：\`${evidence.sha256}\`；[原源入口](<${markdownLink(evidence.url)}>)`, '',quoteBlock(evidence.text), '');
  }
  lines.push('## 来源缺口必须随整篇复核', '');
  for (const [label,rows] of [['取证失败',draft.failures],['跳过',draft.skipped]] as const) {
    lines.push(`### ${label}`, '');
    if (!rows.length) lines.push('无记录（不证明全行业或完整来源覆盖）。');
    for (const row of rows) lines.push(`- ${escapeMarkdown(row.group_id)} / ${escapeMarkdown(row.source)}：${escapeMarkdown(row.reason)}`);
    lines.push('');
  }
  lines.push('本工作包含冻结原文与私有核查上下文，只留 .audit-data；不得随正式稿或公开批准摘要上传。', '');
  return lines.join('\n');
}
