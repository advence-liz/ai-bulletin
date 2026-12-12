# 每日任务已覆盖新增栏目，自动选题仍不是自动发布

每天的默认任务从 12 个来源采集元数据，为软硬件、国内外模型、Coding 对比、商业化与金融等栏目生成有界待核队列。空栏目、来源失败和取证限制都保留；不调用模型补新闻，也不跳过发布审核。

## 一个定时任务输出三层材料，不把候选当成事实

| 阶段 | 默认产物 | 边界 |
|---|---|---|
| 闭合日采集 | candidates.json / candidates.md | 当前快照，不证明历史或全市场覆盖 |
| 自动选题 | editorial-shortlist.md / editorial-columns.md / editorial-decisions.json | 主短名单最多 6 组，每栏目最多 2 组；均待原文核查 |
| 已有原源取证 | evidence-pack.json | 仅支持固定 arXiv 摘要、Codex 发行正文；其他来源明确跳过 |

工作流为 `.github/workflows/daily-candidates.yml`，计划时间为每天 **01:17 UTC / 北京时间 09:17**，按最近已结束的北京时间自然日采集。GitHub 调度可能延迟，计划时间不是准点承诺。

在 Actions 的 **Collect daily candidates** 成功运行下，下载 `daily-candidates-<run_id>` artifact，优先看 `editorial-columns.md`；再看原始候选与来源状态。产物保留 30 天，不是永久新闻归档。完整 HTTP 响应、完整网页与私有费用账本不随候选产物上传；已有取证器的冻结摘要／发行说明可能保留在 evidence-pack.json，新来源不导出完整正文。

## 来源按格式分别验证，不给公司名称附加可信度分数

| 来源 | 实际入口 | 主要栏目线索 |
|---|---|---|
| OpenAI | https://openai.com/news/rss.xml | 模型、应用、商业化、行业 |
| Simon Willison | https://simonwillison.net/atom/everything/ | 人物与评论；全站内容需筛选 |
| arXiv cs.AI | https://rss.arxiv.org/rss/cs.AI | 研究与 Coding 评测线索 |
| Codex | https://api.github.com/repos/openai/codex/releases?per_page=5 | Coding 软件发行 |
| Google | https://blog.google/rss/ | 软件、硬件、国外模型；混合内容需筛选 |
| NVIDIA | https://blogs.nvidia.com/feed/ | 硬件、边缘 AI、行业 |
| Meta | https://about.fb.com/feed/ | AI 眼镜、软件及行业；混合内容需筛选 |
| DeepSeek | https://api-docs.deepseek.com/updates.md | 国内模型版本与应用 API |
| ZCode | https://zcode.z.ai/en/changelog | Coding 桌面产品与模型接入 |
| Qwen Code | https://api.github.com/repos/QwenLM/qwen-code/releases?per_page=5 | Coding 客户端与 SDK |
| Salesforce | https://investor.salesforce.com/rss/pressrelease.aspx | 商业化、公司财报与金融线索 |
| AWS | https://aws.amazon.com/about-aws/whats-new/recent/feed/ | AI 软件、模型提供方开放与行业 |

这些来源都经过真实 GET 与格式解析验证。RSS／Atom 复用原解析器；DeepSeek 复用 CommonMark 的日期章节；ZCode 按真实 HTML 结构读取日期卡片；Qwen REST 校验仓库、标签、记录 ID 与公开稳定状态。合法空 feed 是成功的静默快照，异常结构不是零更新。

模型栏目未覆盖所有国内外厂商，金融栏目也不是完整融资数据库；上述表是来源覆盖范围，不是新闻召回率或事实真实性证明。公司级收入、融资与并购仍需读正式公告及监管文件，不推成 AI 独立收入或交易已完成。

## 标题只提出阅读问题，客户端、模型与 benchmark 不混写

栏目使用同源标题及已取得的 arXiv 摘要作线索，保留全部未入短名单的材料：

- **硬件：** 要有 AI 或明确 AI 产品线索，普通“设备”或游戏新闻不自动入选；核对宣布、预订、交付与实际使用条件。
- **软件：** 客户端、SDK、API 更新保留为软件材料；Qwen Code 或 ZCode 发行不冒充基础模型更新。
- **模型：** 需要明确模型或版本及更新／开放线索；Gemini App 接入功能不当成 Gemini 基础模型首发。提供方开放日与模型首次发布日期分别核查。
- **Coding 对比：** 新模型或 Coding 评测只进入待对比原文队列；benchmark、版本、harness、预算、重试和披露方未对齐，不自动排名或跑分。
- **商业化／金融：** 分开收入、ARR、订单、席位、用量与利润；分开拟议安排、签署协议、完成交割和前瞻预测。

每栏目单独保留最多 2 组。某条材料可对应多个栏目，但不是多份独立证据；栏目队列不会扩大既有 6 组取证／草稿预算。没有合格材料就显示空栏目，不从旧新闻或未知来源借标题补齐。

历史引用扫描同时读取日报与专题。相同 URL、论文或 Codex 版本系列仍只是材料归组；DeepSeek／ZCode 的日期记录单独识别，引用可变日志页面不证明每个未来日期记录都已引用。

## 成本与状态有界，新增来源不会伪造历史恢复

默认共享 180 秒采集时间预算，串行并发上限为 1，每个来源有公平超时份额，单响应上限 8 MiB，无自动网络重试。每源使用独立原始响应目录，避免文件名冲突。已有证据阶段仍最多 6 组、共享 120 秒预算；默认不请求模型。

只标日期的公告保留 `published_raw`、`published_precision=day` 和未知来源时区。`published` 是北京阅读日的窗口定位 bucket，**不是精确发布时间**；日期缺失不以更新时间或执行时间代填。更新日志记录保留日期／版本身份与章节 hash，但不导出章节正文。

新来源只从最新闭合日开始观测，不凭空创建更早覆盖；旧来源水位不重置。状态仅在 main 的采集、队列、取证及产物上传全部成功后快进写回。失败不抹掉旧水位，不强推，断档仍标为待归档核查。

`generate_draft` 仍只在手动明确勾选时尝试，须已有仓库 DeepSeek secret；新栏目没有自动模型评测或正文提取器。默认自动化停在候选和选题，日报／专题继续要求绑定正文的逐条与最终批准。

## 实测证明当前链路能运行，不证明长期选题收益

2026-12-12 本地在最新闭合日完成 12 源采集，全部成功，产生 35 组材料、4 组主短名单；所有栏目均有状态和队列记录。商业化、金融及部分模型／硬件栏目没有合格新材料，明确留空，没有补占位新闻。

本次主短名单均没有已支持的自动原源提取器，因此证据包为 0 份证据、0 项失败、4 项明确跳过；这不是已完成事实审核，也不是四篇自动新闻。选择规则已用实测发现的客户端／模型、普通设备／AI 硬件混淆补回归测试。远端定时任务启用及同窗口跳过的验证以 PR 和 Actions 的实际记录为准。
