# AI 小报

**先验证来源，再生产小报。** 当前项目提供无需 API Key 的 GitHub Release／arXiv 采集与归档对账 CLI，并已整理首期限定来源核验版小报；每日自动生成和 GitHub Pages 尚未配置。

## 阅读最新一期

[2026 年 12 月 11 日：行业、Coding、企业与研究](issues/2026-12-11.md) — 7 个主题、1 项近期预告，涵盖 Anthropic、Google、Codex、人物阅读与研究，逐条注明日期和证据边界。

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

## 测试可离线复现

```sh
python3 -m unittest discover -s tests
python3 -m compileall -q source_audit.py tests
```

项目不使用 Anthropic 或其他模型服务，不保存任何 API Key。远端发布与每日调度尚未配置。
