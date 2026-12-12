# AI 小报

**先验证来源，再生产小报。** 首期小报已整理，阅读版复用 agents-radar；GitHub Pages 已启用，推送 `main` 后由部署工作流发布。另提供候选、待核队列与证据自动任务；模型草稿需显式请求，日报自动发布尚未启用。

## 阅读最新一期

[2026 年 12 月 12 日：AI 商业化、行业与金融资讯，兼看 Coding 验证链](issues/2026-12-12.md) — 8 个主题，包含 Adobe 的 AI 收入、Salesforce 企业 Agent 计费、Rezolve 融资披露，以及原有工程与研究观察。区分今日更新与近期补读；采用 AI 辅助编辑与原源支持性核查，未经过外部真人复核、产品实测或论文独立复现。

[同日专题：AI 产品与模型观察](reports/2026-12-12/ai-products-models.md) — AI 软硬件、国内外模型进展与 Coding 对比。并列保留不同发布方、测试版本和 harness 的差异，不编全能榜；[直接阅读专题](https://advence-liz.github.io/ai-bulletin/#2026-12-12/ai-products-models)。

[上一期：2026 年 12 月 11 日](issues/2026-12-11.md) — 行业、Coding、企业与研究，6 个主题及 1 项近期预告。

## 一条命令采集，并保留对账证据

需要 macOS 或 Linux、Python 3.12+，无第三方依赖。

```sh
python3 source_audit.py --source all \
  --start 2026-12-09 --end 2026-12-11 \
  --max-pages 10 --time-budget 180
```

- 时间窗为 UTC 左闭右开；默认 GitHub 项目 `cli/cli`、arXiv 分类 `cs.AI`。
- `--repo openai/codex` 可换项目；`--category cs.LG` 可换分类。
- 输出 `.audit-data/runs/<run-id>/report.md`、`report.json`、`requests.json` 和原始响应；历史已见与入库状态在 `.audit-data/state.json`。
- 数据目录默认不提交。原始响应仅用于本地核验；不默认再分发论文摘要、全文或图片。
- 同一输出目录只允许一个进程写入。网络单请求超时 30 秒，整个采集设时间预算，响应上限 8 MiB，arXiv 请求间隔至少 3.1 秒。
- 任一源失败或归档页预算不足，退出码为 1；成功完整遍历为 0。失败保留旧状态，不解释为零更新。

## 对账区分四种情况，不输出伪召回率

| 输出 | 如何解读 |
|---|---|
| archive_not_current_feed | 所查窗口归档有，当前订阅不可见；不是历史漏采 |
| archive_never_seen | 自开始记录以来未从订阅见过；首轮与时间语义差异也会造成 |
| seen_not_ingested | 从订阅见过但未入库；优先排查解析与状态写入 |
| current_feed_not_window_archive | 当前订阅有，指定归档窗口无；时间窗或条目类型差异可能造成 |

GitHub 沿分页走到终点才标完整；只纳入非草稿、非预发布，以 REST `published_at` 定窗。Atom 没有预发布标志，因此当前比较只包含 API 已确认的正式版本，未确认 ID 另列。

arXiv 以无版本论文 ID 对账，保留原版本化 ID。API 使用 `submittedDate` 条件检索、`published` 定窗，RSS 是公告流，两者不保证同批。只有取到 API 报告的 totalResults 才标查询遍历完成；这不证明 API 包含所有现实研究成果或 RSS 应包含这些记录。总数变化、空页和预算不足均不标完整。

## 真实运行已证明基本链路，尚未证明长期可靠

2026-12-11 实测 `[2026-12-09,2026-12-11)` UTC：

| 来源 | 查询／归档遍历 | 窗口内 ID | 当前订阅比较 ID | 已见未入库 |
|---|---|---:|---:|---:|
| GitHub cli/cli | 沿分页到终点 | 1 | 10 | 0 |
| arXiv cs.AI | 取完查询报告总数 | 461 | 403 | 0 |

GitHub 窗口内唯一正式版本被当前订阅覆盖。arXiv 窗口有 202 个 ID 不在当前 RSS；首轮记录和提交／公告日期差异都可能解释，**不是 202 个漏采**。

首次真实运行发现 GitHub 数字仓库分页链接触发范围检查，已补回归测试，最终以配置的 owner/repo 路径继续翻页，避免跨仓请求。原始失败记录保留在本地。

限制：目前只有两个适配器；不自动补写归档条目为“订阅见过”；尚无连续可靠率、全行业覆盖或内容可信度自动判定。后续应保留连续已见历史，用闭合窗口反复对账，并核查许可、范围漂移和维护成本。arXiv 重复查询尚未实现跨运行缓存，遵循其使用建议，同一天不要反复执行相同查询。

## 阅读版复用 agents-radar，不再另写静态框架

已复用 [agents-radar](https://github.com/duanyytop/agents-radar) commit `c847fc58f14a09023218648cd7a1d5acdd5f8324` 的 DeepSeek provider、静态阅读器、manifest/RSS 生成器与 43 个测试。代码位于 `vendor/agents-radar/`，保留上游 MIT 许可与来源记录；目前是最小模块复用，不是全量迁移，也尚未启用上游全部采集栏目。

```sh
npm ci --ignore-scripts
npm test
npm run typecheck
npm run build
python3 -m http.server 8765 --bind 127.0.0.1 --directory dist
```

浏览器打开 `http://127.0.0.1:8765` 可阅读现有小报；原文仍由 `issues/` 维护，构建映射到上游归档格式。阅读器提供中文阅读排版、栏目跳转、日期归档、搜索和明暗主题，支持手机宽度。

专题使用 `reports/YYYY-MM-DD/ai-products-models.md`，必须配套 `ai-products-models.review.json`；与日报使用同一审核校验，每篇最多 18 条完整批准的主张，不沿用旧正文批准。构建先验证所有日报与专题，再写阅读页和 RSS；同一日期可选择两种内容。专题目前仍需人工选题与 AI 辅助编辑，未新增自动采集或自动模型评测。

Pages 入口：[AI 小报](https://advence-liz.github.io/ai-bulletin/)，RSS：[订阅](https://advence-liz.github.io/ai-bulletin/feed.xml)。部署工作流位于 `.github/workflows/pages.yml`，推送 `main` 或手动触发后，执行测试、类型检查、构建与部署；是否上线以该提交的 Actions 部署结果为准。构建中的站点地址可用进程变量 `SITE_URL` 配置。

Pages artifact 使用 run ID／attempt 命名，上传与部署显式选择同一产物，避免重跑作业产生同名歧义。部署前只读检查当前产物可见性：最多 12 轮、单次请求超时 10 秒，整个检查步骤限 2 分钟；零匹配有界等待，重复匹配或 API 错误失败，不随意选取旧产物。这不是跨 API 原子一致性或必达保证。

DeepSeek 最小真实测试：环境已有 `DEEPSEEK_API_KEY` 时运行 `npm run probe:deepseek`，调用复用 provider 处理一条公开发行正文；使用 `deepseek-flash`，不保存密钥，有调用超时且无自动重试。结果仅写入忽略的数据目录；结构、来源 ID、中文校验不替代事实核验。

已验证真实 provider 调用、浏览器正文、主题切换与搜索输入；新增正文 Markdown 渲染回归测试，避免中文强调标记泄漏。验证 CI 与 Pages 部署分开：前者上传构建产物，后者部署静态站；两者均不调用模型、不自动采集。

### 上游改动保持小而可追踪

- DeepSeek 默认模型修正为已实测的名称，调用参数适配，添加超时及完整输出检查。
- manifest 新增单期小报类型，站点地址改为配置；阅读器移除上游社群链接，改本站名称，固定 CDN 版本并容忍浏览器存储不可用。
- 后续仍需接入其采集／调度模块，并补跨源事件去重、失败重试状态与内容质量检查；现有 Python 归档对账作为独立验证工具保留。

## 每日先采集候选，不直接把快照发布成新闻

`daily_candidates.py` 复用现有请求限额、超时、重定向白名单、解析、锁和原子写入，默认扫描 **12 个官方／原始来源**：原有 OpenAI、Willison、arXiv、Codex，加上 Google、NVIDIA、Meta、DeepSeek 更新日志、ZCode、Qwen Code、Salesforce 财报源和 AWS What's New。按软硬件、国内外模型、Coding 对比、商业化、金融等栏目提出待核材料，不调用模型、不修改日报或专题，也不把抓到等同于入选或发布。

```sh
python3.12 -m pip install -r requirements-editorial.txt
python3.12 daily_candidates.py
# 默认扫描执行时刻前 24 小时，UTC 左闭右开；可指定 --start / --end。
```

输出 `.audit-data/daily-candidates/export/candidates.json` 和 `candidates.md`；原始响应留在同目录的 `raw/`。默认 180 秒共享时间预算、串行采集，每个来源有独立超时份额和原始响应目录，避免单源拖住其他栏目。只标日期的更新日志保留日精度与未知时区，`published` 仅作北京阅读日窗口定位，不伪造精确发布时间。每个来源分别记录成功、失败、日期缺失与范围；失败退出码为 1，同时保留其他来源的候选。来源响应的 URL、状态、抓取时间与 SHA-256 贯穿候选和编辑队列，不导出本地原始文件路径。缺失发布时间不使用更新时间代替。单次、单源内按材料 ID、来源条目 ID、公告类型与原始 URL 组合去重，保留同一作品的不同版本／公告；不宣称跨源事件去重或连续已见历史。

arXiv 候选保留 RSS 原始 guid、`announce_type`、作品 ID、显式版本、原始公告日期和日期口径。`new`、`cross`、`replace`、`replace-cross` 是来源公告类型，不直接评定新颖性或实质增量；没有版本不推定 v1，guid 与 URL 冲突时保留原值、标记待核，不选择其中一方猜版本。尚未获取首版提交时间、版本提交时间或正文变化证据。

`.github/workflows/daily-candidates.yml` 配置每天 01:17 UTC（北京时间 09:17）及手动触发；默认只采集、建队列和冻结证据，不调用模型。作业有仓库内容写权限，但仅在 `main` 且采集／队列／取证全部成功、artifact 上传成功后提交 `state/collection.json`，不提交新闻。导出保存为 30 天 Actions artifact，不上传原始响应或私有费用账本。Actions 定时执行可能延迟，30 天产物保留也不是永久归档。

**范围限制：** 当前 feed 快照不是历史归档；Codex 只看最新 5 条，预发布可能挤占窗口；arXiv 时间是公告而非首次提交；Simon 全站内容需要另做 AI 相关性筛选。候选数量不是新闻量、召回率或可信度。后续再接原文核验、事件归并、编辑质量闸门与草稿评审；DeepSeek 密钥未上传 GitHub。

2026-12-11 本地真实扫描 `[2026-12-10T16:00:00Z,2026-12-11T11:00:00Z)`：四源请求成功，窗口候选分别为 0、3、403、3；这是一次当前快照验证，不是长期可靠性结论。

## 候选先收敛成待核短名单，不按来源名气凑新闻

```sh
python3.12 -m pip install -r requirements-editorial.txt
python3.12 editorial_triage.py
# 默认读取每日 candidates.json，参考 issues/ 中曾引用的链接。
```

历史链接解析复用固定版本 `markdown-it-py` 的 CommonMark 解析器，不维护手写 Markdown 正则；DeepSeek 日期章节也复用该解析器。原始归档工具 `source_audit.py` 仍为标准库实现。历史扫描同时读取 `issues/` 与已入库的专题链接；可变更新日志的页面引用不冒充某个日期记录已引用。

`editorial_triage.py` 只提出原文阅读队列：**主短名单最多 6 组；每栏目另保留最多 2 组**，研究最多 2 组、Coding 最多 1 组的主队列限制继续有效，其他材料全部保留。策略 `contextual-review-queue-v3` 使用同源标题与已取得的 arXiv 摘要作为线索；软件客户端更新不冒充基础模型更新，普通设备新闻不自动成为 AI 硬件，Coding 对比必须另核测试版本、框架与预算。栏目无合格材料就显示空缺，不补占位新闻；上限和权重仍未经过读者价值校准。

arXiv RSS／Atom 的作者摘要贯穿候选和队列，最多 12,000 字符，超限保留 `oversized` 状态而不截断；Markdown 仅显示最多 400 字符的标注预览，完整内容保留 JSON。其他发布方正文不当作摘要导出；旧材料、未知来源或其他来源的摘要不能借给新条目建立资格。`available` 必须对应非空字符串，非法输入在写产物前拒绝。

- 同 URL、同论文 ID、同 Codex 版本系列归组，保留每个原始 ID／版本。归组不是语义事件去重，也不证明独立佐证；同标题不同链接不合并。
- 官方发布者的外围消息不会仅凭名称入短名单。标题信息不足转 `needs_context`，不是永久淘汰；单独补丁号先待补正文。
- 历史日报中的 Markdown 链接曾引用的目的地址转 `previously_cited_needs_update_check`，不当新故事入短名单；支持平衡括号、转义、可选标题、尖括号及参考式链接，不把代码内示例链接当引用。曾引用不证明正文未变化，未引用的新版本仍可待核；资格只由未引用材料及对应来源自己的标题／已取得 arXiv 摘要建立，旧材料或其他来源的标题不能替新条目提供资格。
- 短名单状态固定为 `needs_original_review`，全局及每组 `publishable=false`。没有自动摘要、原文事实验证或自动发布。

输出 `editorial-shortlist.md`、`editorial-columns.md` 和 `editorial-decisions.json`，保留候选采集批次、生成时间、来源响应 hash、原始时间字段、版本／公告身份与发行正文 hash；这些只是溯源元数据，不是事实验证。来源失败或未提供全部配置来源时 `collection_ok=false`；合法空 feed 的成功观测不误报失败，也不补写新闻。每日工作流在采集后执行栏目选题，保留空栏目及失败状态。默认上传候选／队列、原证据及恢复计划／状态建议，不上传原始响应；显式生成时另保留待审草稿及零模型审核包。新栏目仍需读原文，自动取证只支持已有的 arXiv 与 Codex 适配器，其他来源明确标为待人工原文核验。跨源语义归并、独立事实认证与自动发布尚未实现。

[每日栏目与来源说明](docs/daily-editorial-columns.md) 列出来源、日期口径、超时与队列上限，以及 Actions 产物位置。

## 原始证据先冻结，再生成不可发布的草稿

```sh
python3.12 editorial_evidence.py
# 默认读取编辑队列，输出 .audit-data/editorial-evidence/export/evidence-pack.json。
npm run draft:editorial -- --input .audit-data/editorial-evidence/export/evidence-pack.json
# 密钥只从进程环境 DEEPSEEK_API_KEY 读取；不要写 .env 或粘贴到仓库。
```

证据层仅支持固定版本 arXiv 作者摘要和固定 Codex 发行正文；每组选择一个明确版本，最多 6 组，共享请求时间预算。arXiv 首版提交、版本提交、RSS 公告时间分别保留；没有版本不猜 v1，返回版本不符直接失败。Codex 正文 hash 与候选不一致时要求重采，不把变化偷偷当成原证据。每条证据上限 12,000 字符，超限不截断；其他来源明确跳过、失败来源继续展示。arXiv 摘要范围不包含完整实验、图表或独立复现。

草稿复用现有 DeepSeek provider，最多一次请求、90 秒单请求超时、无自动重试；输入文件最多 2 MiB、证据 JSON 最多 80,000 字符。模型只接收冻结的公开证据投影，不接收本地批次、错误日志、密钥或个人上下文。检查完整 JSON、分组／证据归属、最多每组三条主张、中文文本和精确连续引文；未知来源、错误 hash、缺组、虚构引文等均拒绝。空证据不调用模型、不虚构新闻。

另外强制每条主张以作者／发行说明／发布方／出版方归因开头，保守省略“首个／首次／first-ever”等未核优先性表述；阿拉伯数字必须在该条精确引文中出现，不得从全文其他位置借数字。只归一化带符号十进制、千位逗号、小数尾零与 `%/％`；百分数不等于裸数字，不做科学计数法、单位换算或中文数词的完整语义判断。

**这些检查不是语义支持或事实真实性证明。** 所有草稿及分组固定 `publishable=false`，所有主张固定 `needs_semantic_review`。逐条复核归因、数字／单位、条件、复合句的每个分句和重要反证，不能因为引文存在就判真；数字的主体、条件、分母、比较关系和重要反证仍须人工核查。输出只允许 `.audit-data/` 下的 `pending-draft.json` 和 `pending-draft.md`，不写 `issues/` 或 `dist/`。文件逐个原子替换、写入互斥，不是整个产物包的原子事务；中断遗留锁需先检查再处理。

每日工作流默认无模型。手动勾选 `generate_draft` 才尝试生成，须已有仓库 DeepSeek secret；本地密钥没有上传。未配置时显式生成失败，不冒充已生成。不提交候选／草稿，不触发草稿 Pages 发布。闭合窗口观测状态现在可持续保存；历史归档完整恢复与自动发布恢复尚未实现。

2026-12-11 本地真实链路：409 条候选 → 408 组 → 2 组短名单 → 2 份固定版本作者摘要 → 一次 DeepSeek 请求生成 6 条待审主张。结构和精确引文检查通过；初步逐条阅读不能替代独立实验、优先性核查或正式发布审核。该记录不代表长期选题收益或可靠率。

[本轮质量验证](docs/editorial-quality-2026-12-11.md) 记录同池对照、旧草稿政策回放与真实新草稿，明确不将规则通过率写成事实准确率或读者价值提升。

## 原源审核保留人工复核，默认不花模型调用

```sh
npm run review:facts -- --input .audit-data/editorial-draft/pending-draft.json --mode rules
# 可选：显式请求一次 DeepSeek 原源支持性初审；需要已有进程密钥。
npm run review:facts -- --input .audit-data/editorial-draft/pending-draft.json --mode model
```

| 路径 | 输出与边界 |
|---|---|
| 默认 `rules` | 零模型调用；每条 `unresolved`，附分句、数字、条件、归因及反证核查问题 |
| 可选 `model` | `source_supported / partial_support / source_contradicted / unresolved`；仍须人工复核 |
| `--decisions <JSON>` | 用报告的 `claim_id` 作键，值含 `verdict`、`reason`、可选 `quote`；记录是操作方自述，不认证身份或现实真伪 |

模型引文必须在冻结原源中精确连续出现，JSON 重复键、未知主张、未知认证字段和虚构引文直接拒绝。报告与所有主张不提供独立证实，固定 `publishable=false`，不写入 `issues/` 或 Pages；`source_supported` 只表示所给材料支持该陈述。`--output` 仅允许 `.audit-data/` 内真实目录，文件逐个原子替换、写入互斥，不是整个报告包的原子事务；遗留锁需要先核查，不自动抢锁。

**成本闸门先于请求。** 每次至多一次请求、最多 6 条新增／变化主张、提示最多 24,000 字符、输出 `max_tokens=2500`，90 秒请求超时、无 SDK 自动重试。按主张及冻结证据指纹复用，生成时间变化不重审；本地 UTC 每日默认最多 2 次尝试，失败／未完成尝试也占预算。私有账本最多 200 条／1 MiB；同主张失败或中断后不自动重试。实际 token 用量（若服务返回且一致）留在 `.audit-data/fact-cache/`，金额未计算，不把未知费用写成零。

该账本**不是跨设备共享配额或 DeepSeek 账户总预算**；清空／更换账本也不代表账单归零。现有草稿生成不在这份事实初审账本内，也不能追溯其历史费用。默认每日任务没有付费调用；显式生成草稿后，只追加 `rules` 审核包，不加第二次模型请求。参考 [DeepSeek 请求／用量契约](https://api-docs.deepseek.com/api/create-chat-completion) 与 [价格说明](https://api-docs.deepseek.com/quick_start/pricing/)，实际金额以账户账单为准。

## 闭合窗口可续跑，但过期历史仍需归档核查

```sh
python3.12 collection_recovery.py
# 同一已完成窗口默认零网络／模型调用；--refresh 才显式重新抓快照。
```

以**北京时间已结束的自然日**为窗口，UTC 表示边界为 16:00。首次空基线仅观察最近一个已结束日；断档只抓一次有界当前快照，默认回看最多 3 天、可设 1–7 天，四源共享最多 180 秒。更老和快照无法证明完整的历史间隔保持 `needs_archive_review`，不将快照成功解释为归档全量恢复、`covered_until` 或召回率。

`observed_until` 表示成功处理的快照窗口边界。公共状态只含固定来源、时间、水位、响应 hash、批次 ID 和待核缺口，不含标题、正文、错误、密钥、个人偏好或费用。CLI 只导出 `collection-state.proposed.json`；工作流串行化且仅在 `main` 的三个前置阶段和 artifact 上传成功后快进写回状态。显式可选草稿失败不撤销已保留的采集证据，也不自动重试模型。失败保留旧水位，远端 main 并发变化时 push 拒绝，不强推。由 GitHub token 写回的状态提交不递归触发普通 push 工作流，也不代表发布新闻。

本地控制器和各输出写入均快速拒绝同目录并发；不要并行运行同目录的独立采集／队列／证据阶段。跳过窗口时只看本轮 `recovery-plan.json`；本地旧候选文件仍可能存在，不能冒充新产物。失败期间的 artifact 只保留 30 天，公共水位不替代永久原文归档。

[事实审核与恢复验证](docs/fact-review-recovery.md) 区分离线测试、真实 CLI 与尚未验证的长期可靠性；不把模型判定或规则通过率当成事实准确率。

## 发布须逐条批准，再绑定整篇正文；改稿后旧批准失效

审核闸门现在接入 `npm run build`，CI 与 Pages 构建不能绕过它。默认零模型调用，准备预览不会批准稿件；真实新闻仍需操作方审核，并经仓库发布权限进入 main。

| 步骤 | 输出／门禁 |
|---|---|
| `prepare` | 私有待审预览、正文／草稿 hash、逐主张 pending 模板及 `publication-workspace.md`；工作包含精确引文、完整冻结材料、来源时间和缺口，不是新闻发布 |
| 人工审核 | 主张可 pending／approve／revise／reject；每条须核查原源支持、归因、数字与条件、时间版本和反证，填写理由；整篇另核最终正文与范围缺口 |
| `stage` | 只有全部主张及整篇明确 approve 才输出私有 Markdown 与公开批准摘要；任何 pending／revise／reject、漏项或旧 hash 均拒绝 |
| 正式构建 | 每篇新稿／修改稿需同名 `.review.json`，正文 hash 与主张标识必须完整匹配；先校验再清理和生成 dist，拒绝并发写入 |

```sh
npm run review:publication -- --mode prepare \
  --input .audit-data/editorial-draft/pending-draft.json \
  --date 2026-12-12 --title 'AI 小报' \
  --output .audit-data/publication-review

# 在私有 publication-review.json 中逐项真实复核并填写：
# claims[].decision / reason / checks，整篇 decision / checks / reviewed_at（UTC ISO）。
# 若须改主张或证据，先修改有效草稿并重新 prepare；不能只改 hash 延用旧批准。
npm run review:publication -- --mode stage \
  --input .audit-data/editorial-draft/pending-draft.json \
  --review .audit-data/publication-review/publication-review.json \
  --output .audit-data/publication-ready

# 只读诊断当前记录，返回 pending / changes_requested / rejected / stale / ready_to_stage。
# inspect 成功退出只表示诊断完成，不代表发布许可；它不写文件或批准记录。
npm run review:publication -- --mode inspect \
  --input .audit-data/editorial-draft/pending-draft.json \
  --review .audit-data/publication-review/publication-review.json

# 获得这篇稿件的明确发布授权后，才将对应 .md 与 .review.json 一起加入 issues/，走 PR。
npm run check:publication
npm run build
```

`prepare` 的工作包集中展示每条主张、精确引文、可点击原源、版本／时间及已有摘要／发行说明全文，方便对照填写 JSON；它不自动补完整论文或独立证据。工作包是 prepare 时的待审材料快照，不自动同步后续 JSON 状态；当前记录用 `inspect` 查看。`inspect` 显示缺失／旧主张、未完成核查及全局阻塞项，只有共享的 stage 校验通过才标记 ready_to_stage；这仍不是正式发布许可。

重复 prepare／stage 只复用**字节完全相同**的已有文件，不重写；任何已填写记录或不同修订包都在写入前拒绝覆盖。每次修订使用新的 `.audit-data/` 目录，保留旧记录，不自动迁移批准、不提供强制覆盖开关。若中断只缺少部分相同产物，再执行可补齐缺失文件；仍不是整包事务。

私有审核理由、冻结原文和模型结果不进入公开批准摘要。摘要只包含编辑批准状态、核查项、主张标识、时间及内容指纹；不认证操作方身份，不证明现实事实。原草稿的 `publishable=false` 不变；正式稿是另行批准的独立产物，CLI 只暂存到 `.audit-data/`，不直接写 `issues/`、提交或发布 Pages。

**权限边界：这不是签名／真人身份认证系统。** 有仓库写权限者可以伪造批准摘要或修改校验代码；模型也能模仿 JSON 格式。闸门拒绝直接提交模型初审报告、未批准模板及不完整／过期记录，但不能技术上证明 JSON 由真人填写。正式发布权依赖 GitHub 仓库／PR 权限；自动任务不生成批准记录，不开启无人审核发布。

现有 2026-12-11 首期稿以**精确正文 SHA-256**保留历史兼容，不补造审核记录、不按日期豁免；哪怕改一个字也需要新批准。正文中的隐藏主张标识保证批准摘要不能静默遗漏某条主张。每个文件独立原子写入，不是整包事务；中断后的遗留锁须先检查再处理。

[发布闸门验证与边界](docs/publication-review-gate.md) 区分真实草稿拒绝、合成批准流程及现有真实站点；本轮没有批准或发布新新闻，也没有调用模型。

## 测试可离线复现

```sh
python3.12 -m pip install -r requirements-editorial.txt
python3.12 -m unittest discover -s tests
python3.12 -m compileall -q source_audit.py daily_candidates.py editorial_triage.py editorial_evidence.py tests
```

项目模型接入使用 DeepSeek，不使用 Anthropic；不保存任何 API Key。仓库已按用户确认改为公开；原始采集响应和模型运行结果仍仅保留在忽略的数据目录。Pages 只发布 `dist/`；每日候选工作流默认不调用模型，待审草稿需显式手动请求，日报自动发布尚未启用。
