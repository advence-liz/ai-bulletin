"""Deterministic metadata triage: a review queue, never a generated or publishable digest."""

import argparse
import hashlib
import json
import re
import urllib.parse
from pathlib import Path

from markdown_it import MarkdownIt

from daily_candidates import ARXIV_ID, METADATA_FIELDS, SOURCES, metadata_lines, safe_link, text
from source_audit import ABSTRACT_LIMIT, lock, moment, save_json
from source_catalog import SOURCE_COLUMNS as EXTRA_SOURCE_COLUMNS

POLICY = "contextual-review-queue-v3"
KNOWN = set(SOURCES)
COLUMN_LABELS = {'hardware': 'AI 硬件产品', 'software': 'AI 软件产品', 'models_cn': '国内大模型',
                 'models_global': '国外大模型', 'coding_comparison': 'Coding 能力对比',
                 'commercialization': 'AI 商业化', 'finance': 'AI 金融资讯',
                 'industry': '行业进展', 'research': '研究观察', 'commentary': '人物与评论'}
COLUMN_CAP = 2
SOURCE_COLUMNS = {
    **EXTRA_SOURCE_COLUMNS,
    'openai-news': ('software', 'hardware', 'models_global', 'coding_comparison',
                    'commercialization', 'finance', 'industry', 'research'),
    'simon-willison': ('commentary',), 'arxiv-cs-ai': ('research', 'coding_comparison'),
    'codex-releases': ('software', 'coding_comparison'),
}
for _source in ('google-blog', 'nvidia-blog', 'meta-news', 'aws-whats-new'):
    SOURCE_COLUMNS[_source] = (*SOURCE_COLUMNS.get(_source, ()), 'commercialization', 'finance')
SOURCE_COLUMNS['aws-whats-new'] = (*SOURCE_COLUMNS.get('aws-whats-new', ()), 'models_cn', 'coding_comparison')
HARDWARE = re.compile(r'\b(?:hardware|glasses|jetson|gpu|chips?|robot\w*|devices?)\b|硬件|眼镜|芯片|机器人', re.I)
SOFTWARE = re.compile(r'\b(?:software|apps?|applications?|apis?|desktop|cli|coding|codex|zcode|transcription)\b|软件|应用|客户端', re.I)
MODEL = re.compile(r'\b(?:models?|llms?|gpt\w*|gemini\w*|deepseek\w*|glm\w*|qwen\w*|kimi\w*|minimax\w*|mistral\w*|llama\w*|claude\w*)\b|大模型|模型', re.I)
MODEL_DETAIL = re.compile(r'\b(?:models?|llms?)\b|大模型|模型|(?:gpt|gemini|glm|qwen|claude|deepseek|kimi|minimax|mistral|llama)[- ]*(?:[vm][- ]*)?\d', re.I)
CHINESE_MODEL = re.compile(r'\b(?:deepseek\w*|glm\w*|qwen\w*|kimi\w*|minimax\w*)\b|通义|智谱|文心|国产|国内', re.I)
COMMERCIAL = re.compile(r'\b(?:pricing|prices?|subscriptions?|enterprise|customers?|licens\w*|commercial\w*|monetiz\w*|revenue)\b|商业化|付费|订阅|定价|收入|企业客户', re.I)
FINANCE = re.compile(r'\b(?:financ\w*|funding|earnings|fiscal|quarter\w*|cash|acquisitions?|valuation|investments?)\b|融资|财报|并购|估值|现金流|资本开支', re.I)
MODEL_CHANGE = re.compile(r'\b(?:introduc\w*|releas\w*|updat\w*|upgrad\w*|launch\w*|new|available|support\w*|preview)\b|发布|升级|更新|开放|新增', re.I)
APP_ONLY = re.compile(r'\b(?:desktop|sdk|cli|apps?|applications?|apis?|qwen code|zcode|connected apps)\b|客户端|桌面|应用', re.I)
CODING_TASK = re.compile(r'\b(?:coding|programming|code|software engineering|swe|terminal.bench)\b|编程|编码|代码', re.I)
AI_HARDWARE = re.compile(r'\b(?:jetson|dgx|ray.ban meta|ai glasses)\b|AI眼镜|AI芯片', re.I)
DATED_RECORD_SOURCES = {'deepseek-updates', 'zcode-updates'}
AI = re.compile(r"\b(?:ai|agents?|agentic|llms?|gpt\w*|claude|gemini|codex|openai|anthropic|deepseek|glm|qwen|kimi|minimax|multimodal|reasoning)\b|language models?|人工智能|大模型", re.I)
PRACTICAL = re.compile(r"\b(?:coding|programming|software|speech|transcription|memory|inference)\b", re.I)
DIRECT_TASK = re.compile(r"\b(?:coding agents?|code generation|program synthesis|software engineering|speech recognition|speech transcription)\b", re.I)
APPLICATION = re.compile(r"\b(?:speech|transcription|audio|voice|image|video)\b", re.I)
RESEARCH_TOPIC = re.compile(r"\b(?:world models?|deep learning|reinforcement learning|neural networks?)\b", re.I)
MEASUREMENT = re.compile(r"\b(?:benchmark\w*|evaluat\w*|experiment\w*|dataset\w*)\b", re.I)
CAPS = {"coding": 1, "research": 2, "commentary": 1, "industry": 2, "application": 2}
CHECKS = {
    "coding": ["读取本组每个发行正文，区分基础版本功能与补丁修复", "确认客户端、可用范围与结果导向回归项"],
    "research": ["读取摘要和论文正文；核对首次提交与版本日期", "核对基准、指标分母、校准前提与复现成本"],
    "commentary": ["阅读本人原文，区分评论与收录引文", "追到被引用原始来源，不把转述计为独立佐证"],
    "industry": ["读取官方正文，确认是否存在 AI 相关的实质变化", "区分宣布、可用、实测与公司判断"],
    "application": ["读取官方正文，确认模型／客户端归属与用户场景", "核对地区、价格、配额和审批边界；未知不代填"],
    "unclassified": ["读取正文确认 AI 相关性；标题信息不足，不直接丢弃"],
}


COLUMN_CHECKS = {
    'hardware': ['区分宣布、预订与实际交付；核对依赖、地区、价格和厂商参数，不以峰值算力代替实测'],
    'software': ['核对客户端版本、模型接入、权限与测试闭环，不把软件更新当成基础模型首发'],
    'models_cn': ['核对精确模型快照、API 别名、许可与平台范围；发布日期不由提供方开放日代填'],
    'models_global': ['核对精确模型快照、推理档位、访问资格、价格和可用范围'],
    'coding_comparison': ['对齐 benchmark/版本、harness、预算和重试；分开厂商自报与独立评测，未验不排名'],
    'commercialization': ['分开收入、ARR、订单、席位与用量；公司总收入不代替 AI 收入，未知利润不代填'],
    'finance': ['分开拟议、签署和交割；核对财务期间、币种、现金流与预测边界，不给个股收益承诺'],
    'industry': CHECKS['industry'], 'research': CHECKS['research'], 'commentary': CHECKS['commentary'],
}


def column_queues(groups, source_status):
    queues, status = {}, {}
    for column in COLUMN_LABELS:
        eligible = [group for group in groups if column in group['columns'] and group['queue_priority'] > 0
                    and group['decision'] != 'previously_cited_needs_update_check']
        queues[column] = [{**group, 'decision': 'needs_original_review',
                           'review_checks': list(dict.fromkeys([*group['review_checks'], *COLUMN_CHECKS[column]]))}
                          for group in eligible[:COLUMN_CAP]]
        configured = [name for name in SOURCES if column in SOURCE_COLUMNS.get(name, ())]
        status[column] = {'label': COLUMN_LABELS[column], 'candidate_groups': len(eligible),
                          'shortlisted': len(queues[column]), 'publishable': False,
                          'failed_sources': [name for name in configured
                                             if source_status.get(name, {}).get('status') == 'failed'],
                          'missing_sources': [name for name in configured if name not in source_status],
                          'scope': 'Per-column metadata review leads only; no automatic publication or rankings'}
    return queues, status


def url_key(url):
    p = urllib.parse.urlsplit(url)
    return urllib.parse.urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path.rstrip("/"), p.query, ""))


def material_key(source, row):
    url = row["url"]
    p = urllib.parse.urlsplit(url)
    if source in DATED_RECORD_SOURCES and row.get('source_record'):
        return f"publisher-record:{source}:{row['source_record']}", 'publisher_record_not_semantic_event'
    if source == "codex-releases":
        match = re.fullmatch(r"rust-v(\d+)\.(\d+)\.(\d+)", row["title"])
        if match:
            return f"codex-version:{match[1]}.{match[2]}", "version_family_not_semantic_event"
    match = re.fullmatch(r"/(?:abs|pdf)/(" + ARXIV_ID + r")(?:v\d+)?(?:\.pdf)?", p.path)
    if p.hostname in {"arxiv.org", "export.arxiv.org"} and match:
        return "arxiv:" + match[1], "paper_identity_not_version_change"
    # Only canonical material identity, not fuzzy title matching or inferred causality.
    return url_key(url), "same_url"


def row_columns(row):
    source, title = row['source'], row['title']
    if source not in KNOWN:
        return set()
    allowed_columns = set(SOURCE_COLUMNS.get(source, ()))
    columns = set()
    core_product = source in {'deepseek-updates', 'zcode-updates', 'qwen-code-releases', 'codex-releases'}
    ai_relevant = bool(AI.search(title) or MODEL.search(title) or core_product)
    if HARDWARE.search(title) and (AI.search(title) or AI_HARDWARE.search(title)):
        columns.add('hardware')
    if (SOFTWARE.search(title) and ai_relevant) or source in {'zcode-updates', 'qwen-code-releases', 'codex-releases'}:
        columns.add('software')
    model_change = bool(MODEL.search(title) and MODEL_DETAIL.search(title) and MODEL_CHANGE.search(title)
                        and not APP_ONLY.search(title)
                        and source not in {'zcode-updates', 'qwen-code-releases', 'codex-releases', 'arxiv-cs-ai'})
    if model_change:
        columns.add('models_cn' if CHINESE_MODEL.search(title) or source == 'deepseek-updates' else 'models_global')
        # A model change is a comparison-review lead, never a measured coding winner.
        columns.add('coding_comparison')
    if CODING_TASK.search(title) and MEASUREMENT.search(title):
        columns.add('coding_comparison')
    if COMMERCIAL.search(title):
        columns.add('commercialization')
    if FINANCE.search(title):
        columns.add('finance')
    if source == 'arxiv-cs-ai':
        abstract = row.get('abstract', '') if row.get('abstract_status') == 'available' else ''
        if AI.search(title + ' ' + abstract) or RESEARCH_TOPIC.search(title + ' ' + abstract):
            columns.add('research')
    if source == 'simon-willison' and AI.search(title):
        columns.add('commentary')
    if AI.search(title) and source not in {'arxiv-cs-ai', 'simon-willison'}:
        columns.add('industry')
    return columns & allowed_columns


def assess(sources, items):
    titles = {source: " ".join(row["title"] for row in items if row["source"] == source) for source in KNOWN}
    if "codex-releases" in sources:
        baseline = any(row["source"] == "codex-releases" and re.fullmatch(r"rust-v\d+\.\d+\.0", row["title"])
                       for row in items)
        if not baseline:
            return "coding", 0, ["只有补丁版本号，未读取发行正文，无法判断功能或重要修复；保留待补语境"]
        return "coding", 6, ["Codex 基础发行进入 Coding 核验队列；版本号本身不证明功能增量"]
    research = []
    for row in items:
        if row["source"] != "arxiv-cs-ai":
            continue
        abstract = row.get("abstract", "") if row.get("abstract_status") == "available" else ""
        context = row["title"] + " " + abstract
        if AI.search(context) or RESEARCH_TOPIC.search(context):
            measured = bool(MEASUREMENT.search(context))
            practical = bool(PRACTICAL.search(context))
            direct = bool(DIRECT_TASK.search(context))
            research.append((2 + int(practical) + int(measured) + int(direct), practical, measured, direct, bool(abstract)))
    if research:
        priority, practical, measured, direct, abstract_used = max(research)
        reasons = ["研究标题/同源摘要出现 AI 主题线索；阅读优先级不是创新、效果或实用价值评分"]
        if abstract_used:
            reasons.append("使用作者摘要语境，不由其他来源或历史材料提供资格")
        if practical:
            reasons.append("含 Coding、推理、记忆或语音等工作流线索；具体适用性未核")
        if direct:
            reasons.append("明确描述编码、软件或语音任务，优先阅读工作流原文；不以泛称 language model 自动加分")
        if measured:
            reasons.append("含评测、基准或数据集线索，优先查任务与分母；不证明实验有效或可复现")
        return "research", priority, reasons
    title = titles["openai-news"]
    if "openai-news" in sources and AI.search(title):
        category = "application" if APPLICATION.search(title) else "industry"
        return category, 4, ["官方标题出现 AI 主题线索；需读原文确认实质变化，不等于可信度或价值评分"]
    if "simon-willison" in sources and AI.search(titles["simon-willison"]):
        return "commentary", 1, ["本人页面标题出现 AI 线索；需区分评论、引文与原始来源"]
    for row in items:
        if row['source'] in {'openai-news', 'simon-willison', 'arxiv-cs-ai', 'codex-releases'}:
            continue
        columns = row_columns(row)
        if columns:
            category = 'application' if columns & {'hardware', 'software'} else 'industry'
            return category, 3, ['已验证的官方来源出现对应栏目线索；进入原文待核队列，不证明能力、收入或交付',
                                 '公司级财报不等于 AI 独立收入；模型／客户端更新不等于同条件 Coding 测评']
    return "unclassified", 0, ["对应来源的标题信息不足或来源未知，保留待核，不由其他来源标题代建资格"]


def validate_metadata(row):
    for field in METADATA_FIELDS:
        value = row.get(field)
        if value is None:
            continue
        if field == "version":
            valid = type(value) is int and value > 0
        elif field == "metadata_warnings":
            valid = isinstance(value, list) and all(isinstance(warning, str) for warning in value)
        else:
            valid = isinstance(value, str)
        if not valid or (field == "abstract" and len(value) > ABSTRACT_LIMIT) or (
                field == "abstract_status" and value not in {"available", "missing", "oversized"}):
            raise ValueError(f"Invalid candidate metadata field: {field}")
    if row.get('published_precision') not in (None, 'day', 'instant'):
        raise ValueError('Invalid publication precision')
    if row.get('source_record') is not None and not 1 <= len(row['source_record']) <= 256:
        raise ValueError('Invalid publisher record identity')
    if row.get("abstract_status") == "available" and (
            not isinstance(row.get("abstract"), str) or not row["abstract"].strip()):
        raise ValueError("Available abstract must be a nonempty string")


def triage(report, published_urls=None):
    published_urls = set(published_urls or ())
    if report.get("schema_version") != 1 or not isinstance(report.get("sources"), dict):
        raise ValueError("Unsupported candidate schema")
    moment(report["start"])
    moment(report["end"])
    records, parents, source_status = [], {}, {}

    def root(key):
        parents.setdefault(key, key)
        while parents[key] != key:
            parents[key] = parents[parents[key]]
            key = parents[key]
        return key

    def connect(first, second):
        first, second = root(first), root(second)
        parents[max(first, second)] = min(first, second)

    for source, result in sorted(report["sources"].items()):
        if result.get("status") != "ok":
            source_status[source] = {"status": "failed", "error": result.get("error", "unknown failure"),
                                     "archive_complete": False}
            continue
        rows = result.get("items")
        if not isinstance(rows, list) or len(rows) > 10_000:
            raise ValueError("Invalid or excessive source items")
        source_status[source] = {"status": "ok", "candidates": len(rows), "archive_complete": False,
                                 "scope": result.get("scope", "snapshot"), "date_basis": result.get("date_basis", "unknown")}
        if isinstance(result.get("request"), dict):
            source_status[source]["request"] = {key: result["request"][key] for key in
                                                ("url", "final_url", "status", "started_at", "bytes", "sha256")
                                                if key in result["request"]}
        for row in rows:
            if not isinstance(row, dict) or not isinstance(row.get("title"), str) or not safe_link(row.get("url")):
                raise ValueError("Invalid candidate metadata")
            validate_metadata(row)
            moment(row["published"])
            key, _ = material_key(source, row)
            record_identity = source in DATED_RECORD_SOURCES and bool(row.get('source_record'))
            connect(key, key if record_identity else url_key(row["url"]))
            record = {k: row[k] for k in ("id", "title", "url", "published")}
            record.update({k: row[k] for k in METADATA_FIELDS if k in row})
            record["source"] = source
            # A citation of a mutable changelog page cannot identify its dated records.
            record["previously_cited"] = row["url"] in published_urls and not record_identity
            if record_identity:
                record['page_previously_cited'] = row['url'] in published_urls
            records.append((key, record))
    grouped = {}
    for key, record in records:
        key = root(key)
        basis = 'publisher_record_not_semantic_event' if key.startswith('publisher-record:') else (
            "version_family_not_semantic_event" if key.startswith("codex-version:") else (
                "paper_identity_not_version_change" if key.startswith("arxiv:") else "same_url"))
        group = grouped.setdefault(key, {"group_basis": basis, "items": [], "sources": set()})
        group["sources"].add(record["source"])
        if record not in group["items"]:
            group["items"].append(record)
    groups = []
    for key, group in sorted(grouped.items()):
        sources = sorted(group["sources"])
        items = sorted(group["items"], key=lambda item: (item["source"], item["published"], item["id"]))
        new_items = [row for row in items if not row["previously_cited"]]
        new_sources = {row["source"] for row in new_items}
        category, priority, reasons = assess(new_sources, new_items) if new_sources & KNOWN else (
            "unclassified", 0, ["没有可独立建立入选资格的已知来源新材料；保留待核"])
        previously_cited = not new_items
        decision = "previously_cited_needs_update_check" if previously_cited else (
            "needs_context" if priority == 0 else "not_shortlisted")
        groups.append({"id": hashlib.sha256(key.encode()).hexdigest()[:20], "key": key,
                       "group_basis": group["group_basis"], "items": items, "sources": sources,
                       "category": category, "columns": sorted(set().union(*(row_columns(row) for row in new_items))),
                       "queue_priority": priority, "reasons": reasons,
                       "decision": decision,
                       "review_checks": CHECKS[category], "publishable": False,
                       "independent_corroboration": False, "latest": max(item["published"] for item in items)})
    # Stable priority; date strings are UTC-normalized by the collection contract.
    groups.sort(key=lambda group: group["id"])
    groups.sort(key=lambda group: group["latest"], reverse=True)
    groups.sort(key=lambda group: group["queue_priority"], reverse=True)
    shortlist, used = [], {}
    for group in groups:
        category = group["category"]
        if group["queue_priority"] == 0 or group["decision"] == "previously_cited_needs_update_check":
            continue
        if len(shortlist) < 6 and used.get(category, 0) < CAPS[category]:
            group["decision"] = "needs_original_review"
            shortlist.append(group)
            used[category] = used.get(category, 0) + 1
    column_shortlists, column_status = column_queues(groups, source_status)
    missing = sorted(set(SOURCES) - source_status.keys())
    return {"schema_version": 1, "policy": POLICY, "start": report["start"], "end": report["end"],
            "candidate_run": {key: report.get(key) for key in ("run_id", "generated_at")},
            "publishable": False, "collection_ok": not missing and all(
                result["status"] == "ok" for result in source_status.values()), "missing_sources": missing,
            "source_status": source_status, "shortlist": shortlist, "groups": groups,
            "column_shortlists": column_shortlists, "column_status": column_status,
            "policy_note": "主短名单最多6组，每栏目最多2组；都是原文待核线索，不强行补空栏目或编排名。队列顺序不是经验验证的价值阈值。"}


def render(result):
    lines = ["# AI 小报选题短名单（不是日报）", "", "所有条目均待原文核验，不能直接发布。队列优先级不是事实可信度、创新度或价值评分。",
             f"窗口：[{result['start']}, {result['end']}) UTC；短名单 {len(result['shortlist'])} 组／全部材料 {len(result['groups'])} 组。",
             result["policy_note"], "", "## 来源状态", ""]
    if result.get("missing_sources"):
        lines += ["未提供的配置来源：" + text(", ".join(result["missing_sources"])) + "；采集未完整，不代表零更新。", ""]
    for source, status in result["source_status"].items():
        lines.append(f"- {text(source)}：failed，{text(status['error'])}" if status["status"] == "failed" else
                     f"- {text(source)}：ok，{status['candidates']} 条候选；当前快照，不代表完整归档。")
    lines += ["", "## 优先读原文的材料", ""]
    if not result["shortlist"]:
        lines += ["暂无可凭元数据进入短名单的材料；不补写占位新闻。", ""]
    for group in result["shortlist"]:
        title = " / ".join(sorted({row["title"] for row in group["items"]}))
        lines += [f"### {text(title)}", "", f"阅读分类：{group['category']}；状态：待原文核验；分组依据：{group['group_basis']}",
                  *[f"- 推荐阅读理由：{text(reason)}" for reason in group["reasons"]],
                  *[f"- 待核：{text(check)}" for check in group["review_checks"]], ""]
        for row in group["items"]:
            lines += [f"- 原始记录：{text(row['title'])}，{text(row['published'])}",
                      f"  来源：`{row['url'].replace('`', '%60')}`", *[f"  - {line}" for line in metadata_lines(row)]]
        lines += ["", "同一 URL 或版本系列只表示材料归组，不证明同一新闻事件或独立佐证。", ""]
    counts = {decision: sum(group["decision"] == decision for group in result["groups"])
              for decision in ("needs_original_review", "needs_context", "not_shortlisted", "previously_cited_needs_update_check")}
    lines += ["## 未进入短名单的材料仍保留", "", f"待原文核验：{counts['needs_original_review']}；缺正文语境：{counts['needs_context']}；受队列上限保留待看：{counts['not_shortlisted']}；历史曾引用、待查更新：{counts['previously_cited_needs_update_check']}。",
              "历史引用只按日报中的准确 URL 检查，不证明正文没有变化；未引用的新版本仍可进入核验队列。",
              "所有原始 ID、日期、链接与决策保留在 editorial-decisions.json；没有把未入短名单写成永久淘汰或已发布。"]
    return "\n".join(lines) + "\n"


def render_columns(result):
    lines = ['# AI 小报每日栏目选题（未发布）', '', result['policy_note'],
             '自动采集与选题不等于已读原文、已验证能力或自动发布。', '']
    for column, label in COLUMN_LABELS.items():
        status = result['column_status'][column]
        lines += [f'## {label}', '',
                  f"合格候选组：{status['candidate_groups']}；本栏待核：{status['shortlisted']}。"]
        if status['failed_sources']:
            lines.append('采集失败：' + text(', '.join(status['failed_sources'])) + '；不是零更新。')
        if status['missing_sources']:
            lines.append('未提供来源：' + text(', '.join(status['missing_sources'])) + '；不宣称覆盖完整。')
        entries = result['column_shortlists'][column]
        if not entries:
            lines += ['本窗口没有合格候选；不补占位新闻，保留来源状态和全部材料待看。', '']
        for group in entries:
            title = ' / '.join(sorted({row['title'] for row in group['items']}))
            lines += [f'### {text(title)}', '', '状态：待原文核查；不含生成新闻或能力排名。',
                      *[f'- 待核：{text(check)}' for check in group['review_checks']]]
            for row in group['items']:
                lines += [f"- {text(row['source'])}：`{row['url'].replace('`', '%60')}`",
                          *[f'  - {line}' for line in metadata_lines(row)]]
            lines.append('')
    return '\n'.join(lines) + '\n'


def cited_urls(directory, reports=None):
    root = Path(directory)
    if not root.is_dir():
        raise ValueError("Publication history directory missing")
    urls = set()
    parser = MarkdownIt("commonmark")
    files = list(root.glob('????-??-??.md'))
    if reports is not None and Path(reports).exists():
        report_root = Path(reports)
        if report_root.is_symlink() or not report_root.is_dir():
            raise ValueError('Report history directory must be real')
        files.extend(report_root.glob('????-??-??/ai-products-models.md'))
    for path in files:
        if path.name != 'ai-products-models.md' and not re.fullmatch(r"\d{4}-\d{2}-\d{2}\.md", path.name):
            continue
        if path.is_symlink() or path.parent.is_symlink():
            raise ValueError('Publication history must not use symlinks')
        if path.stat().st_size > 2 * 1024 * 1024:
            raise ValueError("Issue exceeds history scan limit")
        for token in parser.parse(path.read_text(encoding="utf-8")):
            for child in token.children or []:
                if child.type == "link_open":
                    url = child.attrGet("href")
                    if safe_link(url):
                        urls.add(url)
    return urls


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default=".audit-data/daily-candidates/export/candidates.json")
    parser.add_argument("--output", default=".audit-data/daily-candidates/export")
    parser.add_argument("--issues", default="issues")
    parser.add_argument('--reports', default='reports')
    args = parser.parse_args()
    path = Path(args.input)
    if path.stat().st_size > 16 * 1024 * 1024:
        raise ValueError("Candidate input exceeds 16 MiB")
    result = triage(json.loads(path.read_text(encoding="utf-8")), published_urls=cited_urls(args.issues, args.reports))
    rendered = render(result)  # Validate/render before updating any public-facing export.
    columns = render_columns(result)
    root = Path(args.output)
    with lock(root):
        save_json(root / "editorial-decisions.json", result)
        (root / "editorial-shortlist.md").write_text(rendered, encoding="utf-8")
        (root / 'editorial-columns.md').write_text(columns, encoding='utf-8')
    print(f"Editorial review queue: {len(result['shortlist'])} shortlisted / {len(result['groups'])} groups; publishable=false")


if __name__ == "__main__":
    main()
