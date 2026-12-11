# AI 小报深度调研：先补事件与证据，再接自动生成

> 生成：2026-12-11 22:38，UTC+8<br>
> 方法：8 个独立方向＋3 个定向追查（1 轮）＋1 个苏格拉底审查者<br>
> 复杂度：11/12＝范围 3＋来源多样性 3＋分歧 2＋时效性 3<br>
> 预算：研究 agent 11 个，不超过 12；苏格拉底审查使用独立预算，总计 12 个 agent<br>
> 代码基线：`11b394a19f9ca4eb44b1c197a3f66eefb53105ad`<br>
> 总体置信度：中。协议、源码和原源事实可核；目标读者收益、模型闸门效果及恢复可靠性尚未验证。

## 执行摘要：当前缺口不是阅读器，而是候选为何值得读的证据链

**建议保留已经跑通的阅读、采集和输出组件，先修复候选时间／版本信息的损失，补原文与变化证据，再接受约束的模型草稿。不要把“有短名单”“带引用”“Actions 成功”分别升级成价值、事实与可靠性的证明。**

现有四源流水线已经是可验证的候选采集 PoC：来源失败不冒充零更新，材料保留而不永久淘汰，远端产物有明确的未发布状态。但它还没有保存完整的公告类型与来源版本，没有持续的编辑处理状态，也没有原文支持性闭环。关键词和固定配额主要解决阅读队列的长度，尚未证明它们选中了最有价值的信息。【P1、P2】

调研中的两个真实候选说明，不能只按新旧或版本号判断。`2405.16640` 是 2024 年首版、2026 年 v3 修订的综述；定向追查补到了智能体数据、环境与验证器分析的实质扩展，值得作为**旧作修订**候选，而非新论文。`2612.16984` 当前只有 v1，但在 cs.AI RSS 中是 **cross**；其 Search-Engine Bench 的分数衡量归一化任务效用，不是成功率。正确时间身份与正确指标解释，直接决定日报能否提供认知增量。【T2、T4、T5】

不建议现在整仓迁移 agents-radar，也不建议默认引入 RSSHub、Miniflux 和数据库。固定源码证明，这些组件提供不同能力，但都有不适合直接继承的边界。当前可保留 provider、阅读器和 manifest；正文提取优先验证成熟组件，持久订阅和复杂状态等确有需求时再引入服务。低频场景的 Git 小账本是可比较方案，不是已经验证的低成本、可靠性保证。【O1—O5、R1—R5】

| 要解决的读者问题 | 最扎实的依据 | 本轮判断 |
|---|---|---|
| 今天到底新增了什么？ | 日期规范、版本历史、实际公告字段 | 保留作品、版本、公告三层身份，不由更新时间代替新颖性 |
| 为什么这条值得我读？ | 受众相关性研究、推荐研究、编辑实践 | 给出具体认知增量；关键词、点击和固定条数仅作辅助 |
| 摘要有依据吗？ | ALCE、FActScore、原源与注入防御研究 | 逐原子主张查支持与归因；结构检查不能替代核证 |
| 每天能稳定更新吗？ | 平台文档、源码、实际运行记录 | 定时负责唤醒，状态负责恢复；提交与部署分开确认 |

## 关键发现

### 1. 日期必须绑定事件，才能识别新稿、修订与首次发现

| 属性 | 判断 |
|---|---|
| 核心主张 | 首次提交、版本提交、公告、首次观察和首次引用不能互换 |
| 一致性 | CONSENSUS：研究者对不可互换原则一致；逐平台语义仍各由其规范支持 |
| 置信度 | 原则高；具体日期为权威单源可核；“重要更新”需内容证据 |
| 来源 | RFC 4287、RSS 2.0、arXiv 文档、GitHub REST；不是对同一日期的四次独立验证 |

Atom 的 `published` 表达条目早期生命周期事件，`updated` 表达发布方认为重要的修改。RSS 的频道更新时间与条目发布时间不同。arXiv API 的 `published` 是 v1 提交，`updated` 是取回版本提交；RSS `pubDate` 则是公告日期。GitHub release 的 `created_at` 又不是公开发布时刻，发布事件应按 `published_at` 解释。【T1、T2、S1】

> “The date that version 1 of the article was submitted.”<br>
> 中文译述：arXiv API 的 published 指首版提交，而非本地发现时间或分类公告时间。【T2】

> “modified in a way the publisher considers significant”<br>
> 中文译述：Atom updated 的重要性由发布方判断，不能直接当作日报编辑层的重要更新。【T1】

建议保存原始值、时区、精度和事件含义；展示可以简化，但不能丢失依据。时间缺失应保持未知。首次在系统出现的旧资料可以有价值，但应标为首次发现或补读；新版本也可以只是拼写修改，不能自动升级成重要新闻。【T3】

**项目现状：**当前采集已标明 arXiv 是公告口径，没有直接宣称它是首版发布时间。但真实 RSS 的版本化 guid 和 `announce_type` 未贯穿候选导出，因而下一阶段仍需重新获取这些信息，才能可靠判断新稿或修订。手工构造 v1/v2 的单测不证明端到端版本保留。【P1】

### 2. 两篇短名单论文都有阅读价值线索，但不能以相同方式报道

| 作品 | 首版与当前版本 | 当前 cs.AI RSS 事件 | 建议呈现 |
|---|---|---|---|
| 2405.16640 | v1：2024-05-26 17:31:21 UTC；v2：2024-07-18 09:01:52 UTC；v3：2026-12-09 17:50:47 UTC | `replace`，guid 含 v3 | 旧作实质修订；说明新增分析范围 |
| 2612.16984 | 仅 v1：2026-12-10 15:59:56 UTC | `cross`，guid 含 v1 | 首版研究、分类公告；不由 cross 推定全站首次公开时刻 |

**这些日期及版本是 arXiv 单源可核事实，不是独立多源实验验证。** RSS 的午夜日期标签不能补出论文首次公开可访问的精确时刻。【T2、T4、T5】

#### 2405.16640：旧不等于无增量，新版本也不等于突破

追查前，只能确认旧论文更新，重要性尚未核定。追查读取了作者版本说明及 v2/v3 正文，补到具体内容扩展：从多模态数据准备，扩展到智能体训练经验、任务环境、反馈与验证器如何影响监督信号。这不是研究者前后互相否定，而是新增原文证据解决了缺口。【T4】

> “Substantially revised and expanded, with extended analysis of agentic data, environments, and verifiers”<br>
> 中文译述：作者明确称该版实质修订，扩展智能体数据、环境和验证器分析。【T4】

可报道：“这篇旧综述的新版本扩展了智能体训练数据的分析。”不能报道：“今天出现新论文”或“作者以新实验证明更严格验证普遍有害”。它是结构化叙事综合，适合研发、数据和评测方向；默认老板／产品读者可以只看一条具体增量摘要。个人是否值得重读仍取决于已有知识。

#### 2612.16984：搜索系统工程能力不能压成一项成功率

作者提出 Search-Engine Bench：47 个任务覆盖核心搜索管线、模型训练和 RAG；公开开发验证与私有留出评测分离。14 种模型与 harness 配置共 658 次运行，每配置每任务仅一次。作者报告 541 次获得有效且正分解，141 次达到 50 分，15 次满分；这些不同门槛不能互换。【T5】

> “the 0–100 scale measures normalized task utility rather than a completion rate”<br>
> 中文译述：0—100 分是归一化任务效用，不是完成率。【T5】

这条对三个阅读视角都有价值：能运行不等于质量、效率或泛化达标。要保留任务、预算、harness、模型回退和 judge 的条件；低分轨迹的瓶颈诊断不是代表性随机样本。公开仓库存在可以准确报道，但本轮未审计全部资产或独立复现。“首个基准”的优先性未广泛核查，建议省略。

### 3. 价值与证据是两条轴，不能用名气、点击或立即行动代替

| 属性 | 判断 |
|---|---|
| 核心主张 | 价值是对具体读者理解、判断或选择的增量贡献；证据是对具体主张的支持 |
| 一致性 | STRONG：方法方向有多类依据；不是目标个人日报的实验结果 |
| 置信度 | 概念区分中高；角色权重、配额和实际收益未验证 |
| 来源 | 受众相关性研究、新闻推荐综述、新闻价值研究与编辑访谈 |

Schrøder 的情境化研究发现，工作、个人生活和公共联系都能构成相关性；但其 24 人卡片排序与访谈不能推广成老板／产品／研发的固定权重。新闻价值分类描述媒体选择行为，也不是专业用户价值的充分定义。【V1、V2】

> “Work-related matters are a frequent source of relevance.”<br>
> 中文译述：工作相关事项经常构成相关性，但不是唯一来源。【V1】

关键词可以表达关注边界和召回线索，不能完整表达语境。点击有用，却受已展示内容、标题与已有知识影响；不点击也可能因为摘要已经足够。Browser 的五篇优秀文章是一个真实编辑承诺，不是最优条数实验。旧文章的持久解释价值也是纯追新策略的反例。【V3、V4】

建议每条候选只回答四个问题：**新增了什么；谁会更新什么判断；核心主张由什么支持；限制和重复在哪里。** 用途可以是理解、观察、评估或行动。可信但无增量可略过；重要但低证据可保留为明确的观察线索，而不是把重要性兑换成真实性。

**项目现状：**当前最多 6 组、研究 2 组、Coding 1 组只控制队列，尚无目标读者标注证明其价值。部分隐含 AI 主题进入 `needs_context`，其他材料又可能因共享公告时间而以稳定 hash 顺序决定先后。这是可解释但未校准的策略；材料保留不等于积压最终会被处理。【P1】

### 4. 扩源应补信息面，而不是扩大品牌名单

现有组合偏单企业、单 Coding 产品、单研究分类与一位个人发现者。它不是中外产业、应用、人物或研究的完整覆盖。arXiv cs.AI 的官方分类边界尤其重要：机器学习、视觉、自然语言和机器人有专门分类，不能把 cs.AI 当 AI 研究全集。【S1—S3、T6】

| 信息面 | 首期增量候选 | 本轮证据与边界 |
|---|---|---|
| 全球企业与研究公告 | DeepMind RSS | 内容读取成功；生产采集与长期可靠性未验 |
| 应用 | Google AI 官方入口 | 已发现；自动提取方式仍需 PoC |
| Coding 托管产品 | GitHub Changelog | 官方入口可定位；不能由 release 列表覆盖托管功能 |
| 中国企业 | DeepSeek 官方更新日志 | 正文可读；“API 已可用”仍是企业公告，非本轮调用验证 |
| 中国监管 | 网信办公告 | 备案、应用登记与公众可用、模型质量分别解释 |
| 研究 | 少量互补 arXiv 分类 | 组合规则可核，端点完整性需验证；跨分类去重保留版本与事件 |
| 人物与发现 | 保留 Simon；按遗漏增加原始言论源 | link blog 不是全球新闻总入口；回到被引用原源 |

Qwen、BAAI 本轮有搜索发现但正文提取不足，应先作为少量人工核查入口，不承诺已经自动接入。OpenAI 历史某客户端 403 与本次 WebFetch 可读不矛盾；客户端、时间和环境不同，不能据一次成功声称故障永久消失。【S2、S3】

每源应分别记录获取成功、结构有效、更新时间、覆盖范围与使用权。arXiv 周末／假日空流、监管低频公告不能套统一 24 小时告警。达到结果上限、恢复后追不到水位或正文只剩站点标题，都应与真正“没有新条目”分开。

### 5. 精确引文和合法 JSON 只是第一道闸门

| 属性 | 判断 |
|---|---|
| 核心主张 | 结构、溯源一致性、命题支持性与现实真实性是不同检查 |
| 一致性 | CONSENSUS：ALCE、FActScore、规范与安全研究支持不充分性边界 |
| 置信度 | 边界高；中文 DeepSeek 草稿的实际漏放率未知 |
| 来源 | G1—G4；不存在本轮完成的模型或抗注入实验 |

ALCE 区分引用覆盖与引用支持，FActScore 按原子事实评价支持比例；后者本来不评价信息遗漏。它们的自动判定受 NLI／模型准确性、原子拆分和原始领域限制，不可当中文实时日报的真值。【G1、G2】

> “our citation quality evaluation is limited by the accuracy of the NLI model”<br>
> 中文译述：引用质量自动评价受推断模型准确率限制。【G1】

> “FActScore considers precision but not recall”<br>
> 中文译述：事实支持精确率不能代替重要信息召回。【G2】

DeepSeek JSON mode 约束格式，strict schema 是另有接口与子集限制的 Beta 能力；OpenAI-compatible 不代表所有 SDK 辅助接口都兼容。`stop`、非空、JSON parse、合法 sourceID 和精确 quote 仍须分别检查；全通过也不证明命题完整受支持。实际预算应显式收紧，不使用供应商的大上下文或大输出上限作为日报默认值。【G4】

| 建议闸门 | 可以确认什么 | 仍不能确认什么 |
|---|---|---|
| G0：冻结证据包 | 来源、抓取版本、时间、覆盖及 hash 可追溯 | 原源真实、提取没有漏图漏条件 |
| G1：结构与引用 | 输出完整、字段合法、来源已登记、引文存在 | 引文支持整个命题 |
| G2：原子主张支持 | 日期、数值、条件、归因、比较等被所引材料支持 | 来源陈述符合现实、没有决定性反证被省略 |
| G3：来源与安全 | 区分自述与独立支持，限制不可信内容的权限 | 完全抗提示注入或完全事实正确 |
| G4：最终渲染复核 | 标题、合并、翻译未未经审核新增主张 | 任意后续模型润色仍安全 |

表中是可检验建议，不是已验证生产闸门。证据不足允许少写或拒写，但全拒不能伪装成安全收益。摘要、提取全文、图表覆盖和进入上下文的完整性不同；来自图表的关键数字还需核视觉位置、单位和脚注。

BIPIA、InjecAgent 与 OWASP 共同支持另一条边界：外部网页与后续 judge 都可能被注入。分隔符和“不要执行”提醒不是安全边界。生成器只接收冻结数据，不拥有任意抓取、读密钥或发布能力；发布与后续抓取由独立策略控制。此隔离不等于本任务已经抗注入验收。【G3】

### 6. 复用能力，不继承整套流程及其状态语义

| 组件 | 可复用能力 | 本轮核到的限制 | 条件性建议 |
|---|---|---|---|
| agents-radar | provider、阅读器、manifest；少量采集函数参考 | 固定版 release 仅首 10 条；网页正则截 1500 字符；首次限额与失败 URL 仍全写 seen；主流程耦合多次生成、翻译、通知、发布 | 保留现有已验证模块，不整仓搬运 |
| RSSHub | 无 RSS 来源转换、路由与缓存 | limit 非分页；正文与原子缓存能力按路由／后端而异；浏览器路由增加服务成本；本次固定版 AGPL-3.0 | 只有确实缺来源时再接，逐路由验收 |
| Miniflux | 持久订阅、API 分页、个人 read/unread | 缺失／坏日期可能回退当前时间；正文失败保留旧内容；用户阅读不是编辑处理；需要 PostgreSQL | 持续订阅与阅读状态有需求时再考虑 |
| Trafilatura | 正文、日期元数据、文本指纹与近重原语 | 提取与日期不是正确性保证；重复文本计数和 Simhash 是不同机制；不提供新闻事件语义归并 | 用目标样本先验证正文提取，不给通用性能排名 |

上述均基于固定源码、文档和许可，不依据 stars。agents-radar 的同一 commit 出现了全模型调用失败后中止发布，以及次日成功运行；成功记录不证明来源完整、正文获取或内容准确。RSSHub 的具体测试失败、Miniflux 的 `action_required`、Trafilatura 另一 commit 的测试成功，也都不能据此评价整体成熟度。【O1—O5】

> “Mark ALL discovered URLs as seen (not just fetched ones)”<br>
> 中文译述：上游网页实现将所有发现 URL 标为已见，未限于成功抓取。这类行为不能作为可恢复业务处理状态直接继承。【O1】

当前最小组合可以继续用 Python 批处理、现有 provider 和静态阅读器；是否增加 Trafilatura、RSSHub 或 Miniflux，是待 PoC 的条件性选择。成熟组件也有升级、中文动态站点、许可和运维成本，不保证集成后维护更少。

### 7. Actions 可以唤醒低频任务，但恢复与发布必须另有依据

官方说明 schedule 在高负载时可能延迟甚至丢任务，公共仓库长期无活动还可能停用；因此它不是持久任务队列。artifact 有保留期限，cache 有驱逐规则，均不能做唯一业务账本。【R1、R3】

> “some queued jobs may be dropped”<br>
> 中文译述：排队定时任务可能被丢弃，不能把 cron 当必达保证。【R1】

**Git 小账本是低频个人项目的条件性候选。**只保存非敏感来源元数据、处理状态和公开输出，不把个人阅读反馈、兴趣或密钥写进公开仓库。可以按已完成窗口与已闭合窗口计算缺口、设有界补采与重叠回看；但源已删除且无历史接口的数据，不会因存在账本而自动找回。【R4、R5；设计建议】

应区分来源已观察、正文已取得、证据已冻结、编辑已审核、发布意图已保存和部署已确认。它们不应共用一个 seen/read/published 字段；同名来源发布日期与本地发布状态也需清晰区分。

自动发布还有一个明确平台边界：**GITHUB_TOKEN push 不会按普通 push 链路再启动 Pages。**无私有 PAT 的简单候选是同一工作流显式构建、上传与部署；或满足权限和准确版本条件的 dispatch。`workflow_run` 还需检查上游结论及对应 artifact／commit，不能默认其 SHA 就是生成内容版本。【R1、R2】

> “Commits pushed by a GitHub Actions workflow that uses the GITHUB_TOKEN do not trigger a GitHub Pages build.”<br>
> 中文译述：自动 token 推送成功不等于 Pages build 已触发。【R1】

Git 提交与 Pages 部署没有已证实的跨系统原子事务。可保存 pending 发布意图，显式部署，再保存回执；部署成功但回执失败时先查询版本与状态，不把缺回执直接解释成没发布。这是小型恢复协议建议，须故障演练。低频也不保证免费、无冲突或无需人工排障。

### 8. 归因、许可、robots 与可信度分别核查

arXiv 描述性元数据，包括文档所述摘要等字段，采用 CC0；论文内容受具体版本许可约束。arXiv 的托管权不直接授予下游全文镜像权。不能把它的元数据条款推广到企业 RSS，也不能把代码 MIT 许可推广到抓到的正文和图片。【L1、L2】

> “arXiv is not the copyright holder”<br>
> 中文译述：arXiv 不是论文版权持有人，使用者仍需核具体内容许可。【L1】

RFC 9309 明确 robots 规则不是访问授权；允许访问、没有 Disallow、署名或个人项目身份都不能自动证明再分发合法。美国版权局也不提供固定字数或比例的通用安全线，此资料只说明其司法语境，不能认证项目整体合规。【L3】

> “These rules are not a form of access authorization.”<br>
> 中文译述：robots 规则不是访问授权。【L3】

公开可读、个人保存、模型输入、公开自写摘要、短引文、图表及全文镜像分别核权。未知条款不是已证实违法，也不是默认授权。可以优先使用许可明确的元数据并保留归因；不要用“原始响应只本地保存”代替所有来源的保存权判断。

SPJ 可读的 2014 版要求使用原始来源、标明评论及及时醒目更正；本轮未取得 2026 新版完整条文，因此不以旧文认证现行全部规范。官方公告可直接支持“机构宣布了什么”，无需机械要求双源；性能、因果与现实可用性则须按主张强度另核。转载同一原文不增加独立证据。【L4】

## 交叉核验矩阵：读者一致性不等于独立实证

矩阵按主张而非按 agent 计证据根。CONSENSUS／STRONG 表示研究判断与相应资料的一致性，不表示本项目已完成用户或模型实验。规范分别支持各平台的子断言，不合并成同一事实的多源重复验证。

| 主张 | 支持方向 | 原始证据根／类型 | 状态 | 苏格拉底后范围 |
|---|---|---|---|---|
| 各事件时间不可互换 | A2、A3、A5、A7、F1 | 各自平台规范、协议、实际字段 | CONSENSUS | 原则高；个案日期单源可核 |
| 材料归组不证明事件相同或来源独立 | A3、A4、A7、F1 | 版本规则、MMR、提取组件源码、项目样例 | STRONG | 原则中；语义归并效果未验 |
| JSON／ID／精确引文不充分证明支持或真实 | A1、A6、A8、F3 | ALCE、FActScore、伦理与安全资料 | CONSENSUS | 不充分性边界高；实际闸门效果未知 |
| 关键词／点击／固定配额不能单独判价值 | A1、A4、A7、F3 | 受众研究、推荐研究、编辑访谈、当前策略 | STRONG | 方法中；目标个人效用未验 |
| 语义排序一定优于现有关键词策略 | 无直接目标场景实证 | 跨域与新闻研究不能代替本任务对照 | UNVERIFIED | 低；不能据此换掉全部基线 |
| 低频 Git 账本可作为恢复方案候选 | A3、A7、F2 | Git 机制、平台限制、独立开源工作流模式 | STRONG（条件性） | 选择中；恢复效果、成本未知 |
| token push、artifact 和 cache 的具体机制 | F2、A7 | GitHub 官方文档及 action 源码 | 官方单源可核 | 机制高；不是独立多源实验 |
| 当前组件能力与边界 | A3、A7、A2 | 固定版本源码、许可、运行记录 | 源码可核 | 行为中高；组合收益 UNVERIFIED |
| 访问、内容许可与代码许可不能互替 | A2、A3、A8 | arXiv、CC、GitHub、RFC、版权局 | CONSENSUS | 原则高；项目合规未知 |
| 2405 的日期／公告身份与内容扩展 | A5、F1、A7 | arXiv 与作者，多个页面仍同根 | 权威单源可核 | 日期高；范围扩展中；个人价值待验 |
| 2612 的指标定义及作者实验结果 | A5、F1 | 作者论文与作者仓库，同根 | 单源可归因 | 指标解释可核；独立效果 UNVERIFIED |

### 争议与反例已如何处理

1. **“旧论文必须排除”与“所有新版本都重要”都不成立。**2405 的重要性追查前未知，追查补到了具体扩展；仍不能把内容扩展变成实验突破。
2. **“多样性一定损害相关性”不成立，但不能反向保证收益。**新闻研究有同时改善的公开报告，完整统计细节并非全部核到；不能搬成个人日报的效应量。
3. **“先生成再补引用”与“有引用即可靠”不成立。**ALCE 区分内容正确与引用质量，FActScore 不覆盖遗漏；不能靠单一分数判整份日报。
4. **“开源可读就可免费复用全链路”不成立。**代码许可、第三方内容许可、服务成本与目标契约各有边界。
5. **“Actions 成功即可保证下一天不断档”不成立。**实际成功运行只证明该次路径，源历史可取性、恢复和持续性未验。
6. **“Git＋Pages 是原子事务”没有依据。**分别确认 commit、部署和读者看到的版本，不用 exactly-once 或 CDN 瞬时切换保证描述未验方案。

### 尚未解决的证据缺口

- 无目标用户对选题价值、重要遗漏与阅读负担的标注及对照结果。
- 无中文 DeepSeek 草稿的支持审核、抗注入、拒写损失或成本实验。
- 无连续多日补采、恢复点、源过期损失和发布回执故障演练。
- 无目标中文／动态来源的完整提取成功率、日期准确率或资源比较。
- 无逐篇论文、逐站正文／图片的完整权限登记，不给整体合规结论。

## 苏格拉底审查：保留边界，撤掉收益与保证的滑移

独立审查者只审查矩阵与研究摘要，没有重新读原文，也不增加证据根。

| 隐含假设 | 审查结果 | 报告修订 |
|---|---|---|
| 多名研究者读同一篇论文就是多源证实 | 不成立 | 日期、作者声明与实验独立性分开 |
| 时间字段正确就知道该不该入选 | 不成立 | 另查内容增量及个人知识差 |
| 相似内容没有新条件或反证 | 不成立 | 可追溯归组，不永久删除；重要更新单列 |
| 原子 claim 全部获支持就报道平衡 | 不充分 | 另看决定性反证与选择性省略 |
| 提出 G0—G4 就已完成质量闸门 | 不成立 | 明确它们是待实现和待验证建议 |
| Git 小账本一定最低成本且可靠 | 未证 | 只列为低频、允许延迟场景候选 |
| 成熟组件必然减少维护 | 未证 | 能力核对与集成收益分栏 |
| 单源或未复现就是不可信、被证伪 | 不成立 | 保留准确归因，降级效果和泛化主张 |

### 置信度修订

- **恢复方案：**从整条“强”拆成机制高、条件性选择中、恢复效果未知。
- **开源组合：**固定版本行为可核；“最佳组合／维护更低”没有目标实验支持。
- **论文个案：**不再用整条 UNVERIFIED 压低日期事实；独立实验、泛化与个人入选价值另标未知。
- **评价协议：**保留同池、时间回放和人工核证的合理性，不声称已验证该协议足以判长期收益。

### 最重要的三个开放问题

1. **目标读者最想避免哪种损失？**错信、漏掉重要变化、重复阅读与耗时不能由一个总分随意互抵；当前尚无真实偏好排序。
2. **谁按什么规则判“实质更新”和“unsupported”？**需保留混合支持、条件缺失、意见与归因的争议，不能只换一个 judge 就形成真值。
3. **允许多少延迟与不可补采损失？**只有先明确恢复点、来源历史范围与人工成本，才能比较 Git、订阅服务或数据库。

### 盲点

- 首次发现旧资料也可能有价值，最新版本也可能没有增量；新颖性不是日期的同义词。
- 同池对照只衡量池内遗漏，固定独立源清单也不提供全网召回率。
- 一名目标读者的评价是个体内试编，不能推广其他角色或人群。
- 全拒、静默漏采或从未触发的失败路径不能包装成安全成功。
- 公开 Git 状态可能暴露个人兴趣与阅读反馈，持久化方案需守隐私边界。

## 下一阶段优先级：先验证信息契约，再扩生成能力

以下是研究建议，不是已经实现的方案或效果承诺。

| 优先级 | 最小验证事项 | 需要看见的结果 |
|---|---|---|
| 先做 | 贯穿来源 ID、版本、公告类型、各事件时间及候选 run 身份 | 两论文正确区分修订／首版 cross；未知不推算，旧版时间不覆盖 |
| 先做 | 补许可明确的研究摘要与原始正文证据 | 解释为什么值得读、什么是新增，避免只靠标题与 hash 顺序 |
| 随后 | 冻结证据包并输出原子 claim 草稿 | 原文不足、归因错、数字单位错、复合句只获半支持等硬负例能被识别 |
| 随后 | 持久状态与闭合窗口恢复 PoC | 源失败、重跑、晚到、产物写入／部署回执中断分别可追踪，不依赖 artifact 永久留存 |
| 再判断 | 与现有关键词基线作同池对照 | 真实标注显示局部改善，而不是预设语义排序获胜 |
| 最后 | 接自动发布与明确部署回执 | 不依赖 token push 再触发 Pages，发布版本可核；未审草稿不得覆盖既有日报 |

原文提取可先验证 Trafilatura 等成熟组件；不用重新写一套正则抽取框架。来源扩充先选择少量互补原源。DeepSeek 先处理冻结的证据，密钥仅进程使用；远端缺密钥时保持未启用，不上传秘密或假装生成完成。

### 最低评价覆盖与分母

**把错误分三层，不能靠事实支持率替代选题召回。**

- 选题：池内未入选的重要事件／池内全部重要事件；另列固定独立原源发现的池外重要事件。
- 归并：重复漏拦、重要更新误杀、假更新分别附原始计数与清楚分母。
- 草稿：最终放行声明中的 unsupported、contradicted、unresolved 分别报告；闸门漏放率还需闸门前被人工确认的 unsupported 总数作分母。

零分母标 NA。比较时冻结当时可获得的文章及版本、历史已报记录和阅读预算；先只替换一个环节。人工在看系统输出前标事件与重要性，再匿名配对看输出。无独立评审者时明确非独立评价，不伪造人群实验。【E1、G1、G2】

样本应覆盖：关键词命中但无关、无关键词却重要、跨源／跨语言重复、实质修订、纯重发、撤回或冲突、低新闻量与突发高新闻量，以及日期、数值、条件、归因和注入。人工压力样例与自然发生案例分开，不拿前者估算实际错误率。

6 条、研究 2 条、两周试运行、90% 通过等没有本任务实证支持。可作为试编参数，但须定义指标、严重错误规则和权衡；不宣称达到普适验收门槛。

## 各调研方向的完整主题结论

本节按主题合并重复表述，不粘贴 agent 调试过程。

### A1：信息价值与证据定义

- 情境相关性包括工作、生活和公共理解，角色映射只是待验阅读视角。【V1】
- 点击说明消费行为，不解释全部理解与兴趣；候选数只是采集规模。
- 新闻价值分类可查遗漏，不是机械打分器；描述媒体行为不等规范读者价值。【V2】
- 原源、可信度、证据支持与增量分别检查；临床证据框架只能借维度，不能移植为 AI 新闻认证。
- 四项编辑理由与轻量证据状态是综合建议，不是已验证统一制度。【V1、L4】

### A2：数据源覆盖与当前实践

- 现有四源适合 PoC，缺中国企业／研究、更多托管产品、产业采用和人物原始材料。
- DeepMind RSS 有本次读取证据；其他入口须区分搜索发现、提取可用和生产采集。
- release、普通 tag、托管产品 changelog 是不同数据面；前几条不构成完整时间窗。【S1】
- 备案与应用登记不是公众可用或质量背书；动态入口提取不足先降级人工候选。【S3】
- 多分类研究需保留跨分类、版本与公告身份；条数上限和空流日历需要监测。【T6】
- 历史故障和当前成功可并存；逐源获取、结构、范围和使用权分别监测。

### A3：开源复用与实际运行

- 摘取能力契约比继承 agents-radar 主流程更可控。【O1】
- 网页 seen、正文截断和首批限额不能直接作为可靠增量状态。
- 同 commit 的实际失败与成功证明调用健康闸门存在，不证明内容质量。【O2】
- RSSHub 是来源转换层，不是归档与编辑状态；路由、缓存、许可与浏览器成本逐项核。【O3】
- Miniflux 是订阅／阅读状态层，日期回退和失败正文需显式保留来源可信度。【O4】
- Trafilatura 是正文与文本近重原语，不是新闻事件聚类系统。【O5】

### A4：排序、多样性与评价分歧

- 关键词与稀疏历史不足以单独判断兴趣与价值。【V3】
- 多样性不是平均分配；MMR 权衡相关性与重复，不保证特定效果。【V4】
- 编辑承诺的固定条数不是普适最优值，长期可读旧资料可有价值。
- 官方公告与研究修订须按主张与增量处理，不以源数量、收录或版本号自动升级。
- 新闻推荐有离线／线上排序反转的研究摘要，不能只优化离线命中。【V5】
- 读者自报可靠性优先不证明本项目收益；速度、短度和点击都不能单独判胜。

### A5：时间、版本与历史新颖性

- API 提交、版本提交与 RSS 公告分开；首次提交不是精确公开可用时刻。【T2、T3】
- 2405 是旧作 v3 replacement，2612 是首版 cross；两者都可能入选，但理由不同。
- Atom、RSS 与 GitHub 字段同名不等同义。【T1、S1】
- 作品／版本／公告键拆分，允许重要修订再引用，同时保留首版历史。
- DOI 等元信息存在不升版本的例外，单看版本也会漏掉变化。【T3】
- first_seen、入库与已发布引用是本地事实，公开源时间不能代替。

### A6：证据到草稿与质量闸门

- JSON、schema 和完成条件是结构控制；Beta schema 子集与 SDK 兼容需运行验证。【G4】
- 原子支持率、引用覆盖与现实真实性分开，自动 judge 不能自封真值。【G1、G2】
- 摘要、文本提取、视觉覆盖和上下文完整分别标注。
- SDK 重试、单请求超时与任务总时限分开；费用和等待不因 keep-alive 自动受控。
- 输入与 judge 皆是低信任面，应用外部权限边界不可省略。【G3】
- G0—G4 是最低检查候选，需正例、硬负例及正常任务保真评价。

### A7：当前流水线与扩展盲点

- seen 与采集入库不是编辑处理或发布；现有差集为零不证明业务阶段完整。
- 实际前 24 小时窗口没有持续断档账本，前 5 条 release 可能挤掉正式发行。
- RSS 已含版本及公告类型，但导出丢字段；人工 fixture 不能证明端到端保留。
- 标题筛选及固定上限形成阅读偏差，材料保留不自动清理积压。
- 队列缺正文、变化 hash 和完整 run 血缘，仍不能独立支持摘要。
- 本地跨阶段锁、整包原子导出、请求失败账本和预算公平性尚未验；Actions 并发设置不能代表全部本地调用安全。【P1】

这些是研究阶段的范围缺口和条件性风险，不都属于已发生事故。当前代码修复与远端成功依旧有效；不把未实现的完整日报能力反说成此前修复失败。

### A8：归因、再分发与更正规范

- arXiv 托管与逐篇再使用分开，元数据 CC0 与论文许可分开。【L1】
- MIT 与第三方内容不自动共用，许可按资源和用途核。【L2】
- robots、认证、访问条款、速率和再使用权各有范围。【L3】
- 官方宣布可直接归因，不机械双源；效果、因果、外部指控按风险升级核验。
- 更正应说明原断言与修正，不静默覆盖；本轮引用可读历史规范，不冒称新版全文已核。【L4】
- 不存在通用短引文字数安全线；未知权限不认证也不判违法。

### F1—F3：定向追查的新增证据

- **F1：**补到旧综述的作者变更说明与正文扩展，以及 Search-Engine Bench 的任务、评分、单次配置和诊断样本边界；未做全部资产审计或复现。【T4、T5】
- **F2：**核到 token 触发例外、同工作流 Pages、artifact/cache 期限和 Git／部署分离；开源模式存在但恢复效果未验。【R1—R5】
- **F3：**核到时间曝光切分、偏差条件、原子事实精确率不覆盖遗漏与人工评价局限；提出三层错误对照协议，不预设语义策略胜出。【E1、G1、G2】

## 来源附录

同一编号可能列出同一证据根的多个页面，不计为多个独立来源。

### 时间、论文与分类

- **T1**：[Atom RFC 4287](https://www.rfc-editor.org/rfc/rfc4287)；[RSS 2.0](https://www.rssboard.org/rss-specification)。正式规范，各自支持对应字段。
- **T2**：[arXiv API 手册](https://info.arxiv.org/help/api/user-manual.html)；[RSS 字段规范](https://info.arxiv.org/help/rss_specifications.html)。同发布方语义资料。
- **T3**：[版本规则](https://info.arxiv.org/help/versions.html)；[替换规则](https://info.arxiv.org/help/replace.html)；[可用时刻说明](https://info.arxiv.org/help/availability.html)。不能从规则推算未经验证的个案公开瞬间。
- **T4**：[2405 当前历史](https://arxiv.org/abs/2405.16640)；[v3 作者说明](https://arxiv.org/abs/2405.16640v3)；[v2 正文](https://arxiv.org/html/2405.16640v2)；[v3 正文](https://arxiv.org/html/2405.16640v3)。作者侧证据。
- **T5**：[2612 历史](https://arxiv.org/abs/2612.16984)；[v1 正文](https://arxiv.org/html/2612.16984v1)；[Search-Engine Bench 仓库](https://github.com/VectorSpaceLab/Search-Engine-Bench)。作者侧实验与公开入口，非独立复现。
- **T6**：[分类 taxonomy](https://arxiv.org/category_taxonomy)；[RSS 帮助](https://info.arxiv.org/help/rss.html)；[本次 cs.AI RSS](https://rss.arxiv.org/rss/cs.AI)。快照非历史归档。

### 价值、排序与评价

- **V1**：[Schrøder 2019 受众相关性研究](https://reutersinstitute.politics.ox.ac.uk/digital-news-report/archive/publications/2019/news-readers-really-want-read-relevance-works-news-audiences/index.html)。小样本情境化研究。
- **V2**：[Harcup／O’Neill 2017 新闻价值仓储记录](https://eprints.whiterose.ac.uk/id/eprint/95423/)。仓储摘要可核，正文 PDF 未成功解析。
- **V3**：[Personalized News Recommendation: A Survey](https://ar5iv.labs.arxiv.org/html/2106.08934)。推荐机制与评价局限。
- **V4**：[MMR 原始会议摘要](https://people.eng.unimelb.edu.au/ammoffat/sigir98/abstracts/carbonell.html)；[Browser 编辑访谈](https://ghost.org/resources/the-browser-curation-tips/)。算法目标与编辑实践不是统一效果实验。
- **V5**：[swissinfo 离线／线上研究记录](https://infoscience.epfl.ch/entities/publication/a295048a-3624-464f-8639-684a4f2464e6/conferencedetails)；[2026 新闻算法评价研究](https://www.frontiersin.org/journals/communication/articles/10.3389/fcomm.2026.1844993/full)；[NU.nl 作者团队说明](https://interintsys.github.io/news/20260417_3umappapers/)。部分只核到摘要／作者说明，不引用未核效应量。
- **E1**：[MIND 官方方法](https://raw.githubusercontent.com/msnews/msnews.github.io/refs/heads/master/assets/doc/introduction.md)；[Recommendations as Treatments](https://arxiv.org/html/1602.05352v2)；[Howcroft 等人工评价综述](https://aclanthology.org/2020.inlg-1.23/)；[POPROX 研究摘要](https://par.nsf.gov/biblio/10724821-personalizing-diversity-news-recommendation-user-study)。方法与局部实证不直接验证个人日报。

### 证据生成与安全

- **G1**：[ALCE](https://arxiv.org/html/2305.14627v2)。引用与支持评价原论文。
- **G2**：[FActScore ACL](https://aclanthology.org/2023.emnlp-main.741/)；[公开 v2 全文](https://arxiv.org/html/2305.14251v2)。同一研究，不计双源。
- **G3**：[BIPIA](https://arxiv.org/html/2312.14197v4)；[作者防御实现](https://github.com/microsoft/BIPIA/blob/main/defense/README.md)；[InjecAgent](https://aclanthology.org/2024.findings-acl.624/)；[OWASP 2026 注入指南](https://genai.owasp.org/llm2026/llm012026-prompt-injection/)；[防御 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html)。不同实验的攻击率不可混用或迁移。
- **G4**：[DeepSeek JSON](https://api-docs.deepseek.com/guides/json_mode.md)；[Chat Completions](https://api-docs.deepseek.com/api/create-chat-completion.md)；[strict tools](https://api-docs.deepseek.com/guides/tool_calls.md)；[文件解析](https://api-docs.deepseek.com/guides/document_parsing.md)；[OpenAI Python SDK README](https://raw.githubusercontent.com/openai/openai-python/main/README.md)。供应方／SDK 文档，不是本轮兼容或模型效果实测。

### 来源与开源组件

- **S1**：[GitHub Releases](https://docs.github.com/en/rest/releases/releases)；[API 最佳实践](https://docs.github.com/rest/guides/best-practices-for-using-the-rest-api)；[Changelog](https://blog.github.com/changelog/)。接口与托管产品分别看。
- **S2**：[OpenAI RSS](https://openai.com/news/rss.xml)；[DeepMind RSS](https://deepmind.google/blog/rss.xml)；[Google AI 候选入口](https://blog.google/innovation-and-ai/technology/ai/rss/)；[Simon link blog 说明](https://simonwillison.net/2024/Dec/22/link-blog/)；[OpenAI 历史 403 issue](https://github.com/DIYgod/RSSHub/issues/15478)。当前读取与历史报告不作同环境 SLA 比较。
- **S3**：[DeepSeek 更新](https://api-docs.deepseek.com/updates/)；[网信办公告样本](https://www.cac.gov.cn/2026-01/09/c_1769688009588554.htm)；[Qwen 候选](https://qwen.ai/blog?id=qwen3)；[BAAI 候选](https://www.baai.ac.cn/zh-cn/news?formCategoryid=86)。后二者未取得足够正文，不算自动接入验收。
- **O1**：[agents-radar 固定源码](https://github.com/duanyytop/agents-radar/tree/c847fc58f14a09023218648cd7a1d5acdd5f8324)；[web.ts](https://github.com/duanyytop/agents-radar/blob/c847fc58f14a09023218648cd7a1d5acdd5f8324/src/web.ts)；[LICENSE](https://github.com/duanyytop/agents-radar/blob/c847fc58f14a09023218648cd7a1d5acdd5f8324/LICENSE)。固定版本 MIT 行为核对。
- **O2**：[失败运行](https://github.com/duanyytop/agents-radar/actions/runs/48528124400)；[成功运行](https://github.com/duanyytop/agents-radar/actions/runs/48776007865)。读取既有日志，未自行触发。
- **O3**：[RSSHub 固定许可](https://github.com/DIYgod/RSSHub/blob/71ffafcf60ab75d7af2de67e299ab1a2882f2cab/LICENSE)；[缓存实现](https://github.com/DIYgod/RSSHub/blob/71ffafcf60ab75d7af2de67e299ab1a2882f2cab/lib/middleware/cache.ts)；[参数文档](https://docs.rsshub.app/guide/parameters)。该版本 AGPL-3.0，逐使用方式核义务。
- **O4**：[Miniflux RSS adapter](https://github.com/miniflux/v2/blob/4bbf9a3106ce5be500c6a86f30c8c1fa8ec2a905/internal/reader/rss/adapter.go)；[API](https://miniflux.app/docs/api.html)；[固定 LICENSE](https://github.com/miniflux/v2/blob/4bbf9a3106ce5be500c6a86f30c8c1fa8ec2a905/LICENSE)。Apache-2.0 与实际行为分别核。
- **O5**：[Trafilatura 固定去重实现](https://github.com/adbar/trafilatura/blob/16b6fdf4a27a368997ea876097b7ed95a2f202d6/trafilatura/deduplication.py)；[LICENSE](https://github.com/adbar/trafilatura/blob/16b6fdf4a27a368997ea876097b7ed95a2f202d6/LICENSE)；[Python 用法](https://trafilatura.readthedocs.io/en/latest/usage-python.html)。固定版 Apache-2.0，历史版本另核。

### 恢复、发布与权限

- **R1**：[schedule](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)；[token 触发规则](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/trigger-a-workflow#triggering-a-workflow-from-a-workflow)；[Pages 发布来源](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)。平台官方机制。
- **R2**：[Pages 自定义工作流](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages)；[workflow_run](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#workflow_run)；[部署状态实现](https://github.com/actions/deploy-pages/blob/main/src/internal/deployment.js)。与提交不同阶段。
- **R3**：[artifact 保留](https://docs.github.com/en/organizations/managing-organization-settings/configuring-the-retention-period-for-github-actions-artifacts-and-logs-in-your-organization)；[cache 驱逐](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching#usage-limits-and-eviction-policy)；[Pages artifact 默认配置](https://github.com/actions/upload-pages-artifact/blob/main/action.yml)。不要混用默认保留期。
- **R4**：[Git update-ref](https://git-scm.com/docs/git-update-ref)；[Git push](https://git-scm.com/docs/git-push)。本地旧值校验与远端非快进拒绝，不是跨 Pages 锁。
- **R5**：[hitem 工作流](https://github.com/hitem/rss-aggregator/blob/main/.github/workflows/rss_aggregator.yml)；[inexistence 工作流](https://github.com/inexistence/rsshub/blob/main/.github/workflows/generate-rss.yml)；[Miniflux 数据库要求](https://miniflux.app/docs/requirements.html)。实现模式存在，不等于本任务恢复已验。
- **L1**：[arXiv API 条款](https://info.arxiv.org/help/api/tou.html)；[内容再使用](https://info.arxiv.org/help/license/reuse.html)。元数据与论文内容分开。
- **L2**：[GitHub docs 许可范围](https://raw.githubusercontent.com/github/docs/main/README.md)；[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)；[仓库许可说明](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository)。代码与内容覆盖范围分别看。
- **L3**：[RFC 9309](https://www.rfc-editor.org/rfc/rfc9309.txt)；[美国版权局 fair-use FAQ](https://www.copyright.gov/help/faq/faq-fairuse.html)。不认证具体项目或其他司法范围。
- **L4**：[可读 SPJ 2014 版](https://spjethics.org/code/)；[arXiv moderation](https://info.arxiv.org/help/moderation/index.html)。本轮未取得 SPJ 2026 新版全文；arXiv 审核非同行评议。

### 项目直接证据

- **P1**：[固定代码基线](https://github.com/advence-liz/ai-bulletin/tree/11b394a19f9ca4eb44b1c197a3f66eefb53105ad)。三个 Python 入口、tests、README 与工作流只读核对。
- **P2**：[已完成的远端运行](https://github.com/advence-liz/ai-bulletin/actions/runs/48796903925)。先前已下载核验：本次滚动窗口 411 条候选、410 组、2 组短名单；测试、生成队列及上传成功，不等价值／可靠性实验。

### 来源质量与适用性

| 资料类型 | 权威性与新近性 | 可以支持 | 不应外推 |
|---|---|---|---|
| 正式协议与平台文档 | 权威原文；文档会更新 | 对应字段和平台机制 | 具体源 SLA、完整恢复、用户收益 |
| 论文及作者仓库 | 原始研究材料；日期／版本可查 | 作者报告、方法、公开入口 | 独立复现、泛化、纯模型比较 |
| 开源固定源码 | 版本边界明确 | 特定实现行为、许可声明 | 整体成熟度、本任务性能排名 |
| 受众／推荐研究 | 范围与方法各异 | 代理指标局限、评价方法 | 三角色固定权重、个人效果保证 |
| 编辑访谈 | 真实实践，非对照实验 | 可借鉴的编辑标准 | 最优条数或通用长度 |
| 既有 Actions 日志 | 特定运行事实 | 当次成功／失败与步骤 | 长期可靠率、正文准确率 |
| 本轮综合方案 | 可追到上述依据 | 待验证假设与 PoC 顺序 | 已完成实现或已证实收益 |

## 方法与执行边界

1. **复杂度与拆解：**混合技术／编辑任务按技术处理，11/12，使用全部八个方向；已达 8 个初始 agent，不再增加第九文档槽，由证据生成与规范方向补官方文档覆盖。
2. **并行初始研究：**7 个公开研究方向＋1 个实现只读方向，分别用编辑原典、学术研究、官方文档、源码／运行记录和实际论文历史交叉核对。
3. **定向追查：**1 轮、3 个任务，针对论文增量、无私有 PAT 的恢复发布机制和最低评价协议；研究 agent 共 11 个，未超过预算。
4. **交叉核验：**规范化主张，追踪证据根，区分同源多页面、派生说明、直接资料与设计推论，不用 agent 票数代替独立证据。
5. **苏格拉底审查：**对八组关键判断逐项检查澄清、假设、证据、缺失视角和影响；审查本身不增加新证据根。
6. **综合：**保留机制边界，降级比较优势、生产质量、个体收益与法律合规的保证性推断；按读者问题组织结论。

**限制：**资料截至 2026-12-11；主要语言为中文、英文，存在语言和来源选择偏差。本轮没有新增用户访谈、产品模型 API 实验、论文独立复现或恢复演练。部分资料只有摘要／作者说明，部分动态来源及新版政策不可读；没有用第三方转述补成已核原文。本文不是法律意见、完整来源目录或实施验收报告。

**实际改动：**仅生成本研究报告。调研未修改代码、未提交推送、未上传密钥；代码仍在 `11b394a`。此前未跟踪的 `uv.lock` 未改动。当前每日流水线仍是候选与待核队列，不是自动生成／发布日报。
