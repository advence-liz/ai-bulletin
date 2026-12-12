# AI 产品与模型观察 · 2026 年 12 月 12 日

**先分清“产品能做什么、模型更新了什么、测试证明了什么”。这篇专题补齐 AI 软硬件、国内外大模型与 Coding 对比；可以比较已披露的具体任务，不据此排一个全能榜。**

本篇是 12 月 12 日整理的专题，不是所有条目的首发日。OpenAI 材料为 12 月 11 日，ZCode 为 12 月 8 日，GLM 的 Bedrock 开放为 12 月 4 日；Gemini 和 DeepSeek 为 11 月补读，硬件为更早的产品基线与交付规划。以下均为原源支持性核查，没有独立产品实测或模型跑分。

| 你要做什么 | 先读哪里 |
|---|---|
| 判断眼镜、边缘设备值不值得跟进 | 硬件：实际使用条件与交付日期 |
| 选择 Coding 软件而非只换模型 | 软件：ZCode 的多模型接入与操作边界 |
| 跟踪国内外大模型 | DeepSeek、GLM、GPT‑6.3 Astra、Gemini 4 Neon |
| 比较 Coding 能力 | 同一发布方的三项任务表，再看条件差异 |

## AI 硬件：先看交付与使用条件，不把演示当成量产体验

<!-- ai-bulletin-claim:abf0d36fcca5e9182150a2d6d321229f5c0288424ccce07bba6839a715d2bd99 -->
Meta 在 9 月 23 日公告中介绍 Ray-Ban Meta Audio：起价 349 美元，当时开放预订，公告给出的发货日为 10 月 13 日；公司称单次充电最多使用 12 小时，充电盒最多再提供 48 小时。这里是厂商价格与续航宣称，本期未核验当前各地区库存、手机兼容性或真实续航；“不必拿出手机”也不等于设备可脱离手机独立工作。

<!-- ai-bulletin-claim:746d2052d1af68c7f49081a8e1330459def7e66234c2f60cc03e2c7f71494ef3 -->
NVIDIA 在 7 月 15 日文章中介绍 Jetson T3000、T2000，面向机器人与边缘 AI；T3000 标为 865 FP4 TFLOPS、32GB 内存，T2000 为 400 FP4 TFLOPS、16GB 内存。两款模块的计划供货时间是 2027 年第一季度，文章同时称既有 Jetson AGX Thor 开发套件可通过经销商取得；不能把模块规划写成已交付，也不能把 FP4 峰值算力当成某个模型的实测速度。

**产品判断。** 消费硬件先看佩戴、收音、续航、联网和隐私；边缘计算先看模型能否装下、持续功耗、端到端延迟、开发环境和量产时间。二者不是同一类“AI 硬件”，不宜只按算力或演示效果比较。

来源：[Meta 官方产品公告](https://about.fb.com/news/2026/09/introducing-ray-ban-meta-audio-glasses-new-styles-plus-muse/) · [NVIDIA 官方硬件规划](https://blogs.nvidia.com/blog/jetson-thor-robotics-edge-ai-agent/)。两条是历史基线，不是今日硬件新品新闻；未确认后续交付变化。

## AI 软件：ZCode 的更新体现模型接入之外的产品能力

<!-- ai-bulletin-claim:1601e6abe3bc6c19d844f30efd6a5a4cae7370f756392134113bf670be532f55 -->
Z.ai 的桌面产品更新页将 ZCode v4.2.0 标为 12 月 8 日发布，列出官方 Google API 与 Gemini 4 参数配置、MiniMax M4 接入，以及减少重复输出、默认模式下修改记忆文件前确认等修复。12 月 1 日 v4.1.2 还说明，在主 Agent 使用 GLM-5.4、内置子 Agent 保持默认配置时，子 Agent 自动使用 GLM-5.3-Flash。这些是软件接入与默认配置，不等于这些基础模型在当日首发；本期未验证软件实际行为。

**产品判断。** Coding 软件的价值不只由底层模型决定。还要比较仓库索引与上下文、编辑和测试闭环、长任务恢复、Git/worktree、权限确认、日志和模型切换。同一个模型放在不同工具里，不能自动视为同一种产品能力。

来源：[ZCode 官方桌面更新记录](https://zcode.z.ai/en/changelog)。这里不把桌面更新混写成 CLI 发布，也不把“新增模型选项”当成已经完成端到端适配测试。

## 国内大模型：DeepSeek 看 API 与版本，GLM 看新增提供方入口

<!-- ai-bulletin-claim:6d0796bf86b966ee3216b2ca42630b507497a3ee3c2c391cadddd25cb2ba9504 -->
DeepSeek 11 月 13 日更新开放搜索、文件输入、URL 读取、模型安全以及 ASR、TTS 等应用 API；文档说明 deepseek-flash 可在 Messages、Responses 与 Chat Completions 中使用相应能力。这是应用能力与服务端工具链扩展，不是另一个基础模型的首发，也不是本项目已经接入了全部能力。

<!-- ai-bulletin-claim:d5450f0e5ed7650a741d7583b35f95f103d5bca5ac9e054cae892b564e189de9 -->
同一官方日志的 10 月 17 日条目将模型更新标为 DeepSeek‑V4.1‑Flash‑1017，API 名仍为 deepseek-flash；其报告 Terminal-Bench 4.0 为 42.3、DeepSWE v1.1 为 77.0，并分别注明 Claude Code 与 Mini-SWE-V2 框架。这里是厂商报告，不能把 4.0 分数直接塞进下文的 4.1 对比，也不能只凭不变的 API 别名判定历史调用用了同一快照。

<!-- ai-bulletin-claim:ea8fa40c061f4048b449c35c2d777b60f4c9b6081135c79e2499e3a661fa55e2 -->
AWS 12 月 4 日公告称 GLM 5.4 已在 Amazon Bedrock 对符合条件的企业客户开放，可经 US 和 Global cross-Region inference profiles 使用；公告报告 100 万 token 上下文、最多 128K 输出与 Low、High、Highest 三档推理设置。这是提供方可用性公告，不证明模型首次发布发生在 12 月 4 日，也不证明所有地区、账号、功能与价格一致；本期未核验访问资格或实测上下文表现。

**选型判断。** 国内模型需要同时记录“精确版本、API 别名、平台、账号资格、工具格式和价格”。基础模型能力、应用 API 与 Coding 客户端分别核验；本轮未取得足够的同条件数据，不给 DeepSeek 与 GLM 排出 Coding 胜负。

来源：[DeepSeek 官方更新日志](https://api-docs.deepseek.com/updates/?release=releasing-the-full-suite-of-application-apis) · [AWS 的 GLM 5.4 开放公告](https://aws.amazon.com/about-aws/whats-new/2026/12/amazon-bedrock-glm-5-4/)。本轮未充分核验 Qwen、Kimi 等模型的最新版本，不把第三方选型文章当成官方发布记录。

## 国外大模型：新能力、产品入口与推理预算必须一起看

<!-- ai-bulletin-claim:ebd661e74ebe57de12bc61b1300f78e474814ee1b7cebf6b42487a6f61724156 -->
OpenAI 的研究索引将 GPT‑6.3 Astra 介绍文章标为 12 月 11 日。正文称它开始向 ChatGPT、Codex 的 Plus、Pro、Business、Edu、Enterprise 用户以及 API 逐步开放，API 名为 gpt-6.3-astra；每百万 token 的输入、缓存输入、输出价格分别为 8、0.40、40 美元。正文还介绍音视频理解和 Persistent 模式；该模式在部分内部评测中允许每题最多 24 小时，不能将那些结果当作普通请求的能力或时延。

<!-- ai-bulletin-claim:462c903e6f5089b288f85f7ecebd80851a9e6b2ddbdc09494fa440d8dffc9fe6 -->
Google 在 11 月 18 日发布、11 月 23 日更新的 Gemini 4 Neon 文章中，描述长任务、工具调用、多文件调试与重构；报告 100 万 token 上下文，输入、缓存输入、输出价格为每百万 token 3、0.15、15 美元，并列出 Gemini API 付费层及相关订阅入口。它提供四档 thinking 设置，high 为默认；本期未确认每个账号的实际可用性，也不把较低单价直接解释为较低的完整任务成本。

**选型判断。** 先对齐推理档位、缓存命中、工具与重试次数，再比较任务成功率与总费用。音视频理解、长上下文和长时自主运行是不同能力，不能统一写成“模型更聪明”。

来源：[OpenAI 介绍文章](https://openai.com/index/introducing-gpt-6-3-astra/) · [OpenAI 的日期索引](https://openai.com/news/research/) · [Google 介绍文章](https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-4-neon/)。价格是所查公告的标价，不保证今后不变或涵盖所有模式、地区与额外费用。

## Coding 对比：同一张披露表里，不同任务也会有不同领先者

<!-- ai-bulletin-claim:013343dd2a6ce9ece4c7dd0adc815768d75a06bcf96cbb54b3bc9ddfa4ab5482 -->
下表逐项转录 OpenAI 的 GPT‑6.3 Astra 介绍文章，单位为百分比；全部属于同一发布方的对比披露，不是本期独立跑分。表格未充分给出各行完整的 harness、推理档位、重试与预算配置，因此只用来阅读这组报告，不作为统一条件下的排名证明。

| 模型 | Terminal-Bench 4.1 | FrontierCode-AA 2.0 | Vals Code Migration v1.1 |
|---|---:|---:|---:|
| GPT‑6.3 Astra | 67.3 | 48.4 | 89.6 |
| Claude Opus 5.5 | 65.8 | 46.9 | 80.5 |
| Claude Fable 5.2 | 65.8 | 48.8 | 85.8 |
| Gemini 4 Neon | 61.2 | 44.4 | 75.8 |

**表内结论。** Astra 在这张表的终端任务与代码迁移列更高，Fable 在 FrontierCode-AA 列更高；即使只看这一发布方的数据，也不能推出“所有 Coding 任务都由同一模型领先”。原文的 task cost 也不等于 API 单价，本篇不据此编写个人项目的成本承诺。

<!-- ai-bulletin-claim:6c4e3e7185e44471f9b9b8c884a8fb1ed4064be88760a64ca93aa8bde72149e3 -->
另一个需要保留的差异是：Google 自己的公告报告 Gemini 4 Neon 的 Terminal-Bench 4.1 为 65.2%，而上述 OpenAI 表中为 61.2%。Google 还对同一 Neon 报告 SWE-sweep 在 mini-SWE 下为 12.8%、在 Antigravity 下为 39.0%。这些披露说明配置与工具环境必须核对；本期没有原始运行材料，不能断言差异由某个确定原因造成，也不能任选较高值作为“真实能力”。

**国内外怎么比。** 本轮只有国外模型的这一组同源对比表；国内模型拿到的版本、benchmark 和框架不同，不能硬接成全球榜。DeepSeek 的 Terminal-Bench 4.0、Neon 的 FrontierCode 2.0、表中的 FrontierCode-AA 2.0，均先按原名保留，不默认是同一套测试。

来源：[OpenAI 的原始对比表](https://openai.com/index/introducing-gpt-6-3-astra/) · [Google 的自报成绩与 harness 说明](https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-4-neon/)。没有把第三方聚合榜、厂商表与现场测试混为一类证据。

## 怎么补真正的 Coding 对比：统一环境，测完整闭环

<!-- ai-bulletin-claim:8fac5e7893bd2b17c28fd47a5999d5df43fe4e0bc73fb713a1ad61a1d24ff28e -->
SWE-bench Verified 官方说明，它由 500 个经人工筛选的实例组成；完整榜单允许不同 Agent 系统，而 Bash Only 使用 mini-SWE-agent 的最小 bash 环境来帮助比较语言模型。说明还指出 1.x 与 2.x 因动作调用方式和温度设置改变，结果不一定可直接比较。人工筛选任务不等于所有提交天然具备相同框架与预算，也不证明对私人仓库的泛化效果。

**建议的测试口径，不是已完成测试：** 固定同一仓库 commit、依赖与测试命令，分别比较下面四类任务；每次记录精确模型版本、harness 版本、推理档位、并发、超时、重试和实际 token 用量。

| 任务 | 成功证据 | 额外观察 |
|---|---|---|
| 修复真实 bug | 原失败测试转绿，受影响回归通过 | 是否绕过测试或只改测试 |
| 多文件需求实现 | 预先定义的验收项与 E2E 通过 | 是否扩散范围、产生无关改动 |
| 重构与代码迁移 | 行为保持、既有测试与兼容检查通过 | 是否遗漏边界与依赖变化 |
| 前端实现 | 真浏览器交互和截图核验通过 | 是否只做到能构建、未做到好用 |

**结论输出。** 不只写“得分最高”，还写一次成功率、人工接管、回归、总费用和完成时间。没有实测的格子标为未验，不以厂商 benchmark 代填。本专题没有调用模型执行这些任务。

来源：[SWE-bench Verified 官方方法说明](https://www.swebench.com/verified.html)。上面的私有仓库测试清单是编辑建议，不冒充官方 benchmark 配置。

## 来源边界：这是有条件的观察，不是采购认证或全市场榜

本篇分别覆盖消费硬件、边缘模块、桌面 Coding 软件、国内模型与 API、国外模型，以及 Coding 披露对比；未穷尽所有品牌或模型。硬件未上手、软件未安装验收、模型未独立跑分；访问资格、地区、库存、协议和最新价格需另行核验。

采用 AI 辅助编辑与原源支持性审核，没有外部真人复核或独立事实认证。公开审核记录绑定本篇正文和所有主张，不认证审核者身份；原始页面与核查理由仅本地保留。修改后必须重新审核，不沿用旧正文批准。
