"""Daily bounded source snapshots. Candidates only; never writes issues or calls a model."""

import argparse
import hashlib
import json
import re
import time
import urllib.parse
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

from source_audit import Fetcher, lock, moment, parse_feed, save_json

SOURCES = {
    "openai-news": ("https://openai.com/news/rss.xml", "publication"),
    "simon-willison": ("https://simonwillison.net/atom/everything/", "publication; mixed topics, editorial filtering required"),
    "arxiv-cs-ai": ("https://rss.arxiv.org/rss/cs.AI", "announcement; not first submission"),
    "codex-releases": ("https://api.github.com/repos/openai/codex/releases?per_page=5", "REST published_at"),
}
HOSTS = {urllib.parse.urlsplit(url).hostname for url, _ in SOURCES.values()}


def allowed(url):
    try:
        p = urllib.parse.urlsplit(url)
        return p.scheme == "https" and p.hostname in HOSTS and p.port in (None, 443) and not p.username
    except ValueError:
        return False


def safe_link(url):
    if not isinstance(url, str) or re.search(r"[\x00-\x20\x7f]", url):
        return False
    try:
        p = urllib.parse.urlsplit(url)
        return p.scheme in {"http", "https"} and bool(p.hostname) and not p.username
    except (ValueError, TypeError):
        return False


def timestamp(value):
    if not value:
        return None
    try:
        return moment(value).isoformat()
    except ValueError:
        parsed = parsedate_to_datetime(value)
        if parsed.tzinfo is None:
            raise ValueError("Feed date has no timezone")
        return parsed.astimezone(timezone.utc).isoformat()


def selected(value, start, end):
    return value is not None and moment(start) <= moment(value) < moment(end)


def feed_result(rows, start, end, basis):
    items, seen, unknown, unsafe = [], set(), 0, 0
    for row in rows:
        if not safe_link(row.get("url")):
            unsafe += 1
            continue
        try:
            published = timestamp(row.get("published"))
        except (ValueError, TypeError, OverflowError):
            published = None
        if published is None:
            unknown += 1
            continue
        if not selected(published, start, end) or row["id"] in seen:
            continue
        seen.add(row["id"])
        items.append({"id": row["id"], "url": row["url"], "title": row.get("title", ""),
                      "published": published, "updated": row.get("updated"), "evidence_type": "source_metadata"})
    return {"status": "ok", "archive_complete": False, "scope": "current snapshot; no historical recall claim",
            "date_basis": basis, "fetched": len(rows), "unknown_date": unknown, "unsafe_link": unsafe,
            "items": sorted(items, key=lambda item: (item["published"], item["id"]), reverse=True)}


def release_result(rows, start, end):
    if not isinstance(rows, list):
        raise ValueError("Release response must be a list")
    formal = []
    for row in rows:
        if row.get("draft") or row.get("prerelease"):
            continue
        url = row.get("html_url", "")
        if not url.startswith("https://github.com/openai/codex/releases/tag/"):
            raise ValueError("Release link outside configured repository")
        body = row.get("body")
        formal.append({"id": f"github-release:{row['id']}", "url": url, "title": row.get("tag_name", ""),
                       "published": row.get("published_at"), "updated": row.get("updated_at"),
                       "body_sha256": hashlib.sha256(body.encode()).hexdigest() if isinstance(body, str) else None})
    result = feed_result(formal, start, end, "REST published_at; draft/prerelease excluded")
    by_id = {row["id"]: row for row in formal}
    for item in result["items"]:
        item["body_sha256"] = by_id[item["id"]]["body_sha256"]
    result["scope"] = "first 5 release records only; not a complete archive or daily release count"
    return result


def text(value):
    return re.sub(r"([\\`*_{}\[\]<>|])", r"\\\1", " ".join(str(value).split()))


def render(report):
    lines = ["# AI 小报每日候选（未发布）", "", f"窗口：[{report['start']}, {report['end']}) UTC", "",
             "仅扫描当前来源快照，不代表历史归档完整或全行业覆盖。候选还需读原文、筛选和核验，不能当作已选新闻。", ""]
    for name, result in report["sources"].items():
        lines += [f"## {name}", ""]
        if result["status"] != "ok":
            lines += [f"状态：failed；{text(result['error'])}。不是零更新。", ""]
            continue
        lines += [f"状态：ok；候选：{len(result['items'])}；日期缺失／无效：{result['unknown_date']}；不安全链接：{result['unsafe_link']}",
                  f"日期口径：{text(result['date_basis'])}", f"范围：{text(result.get('scope', 'current snapshot'))}", ""]
        for row in result["items"]:
            # Keep untrusted URLs as escaped code, not executable Markdown links.
            lines += [f"- {text(row['title'])} — {text(row['published'])}", f"  来源：`{row['url'].replace('`', '%60')}`"]
        lines.append("")
    return "\n".join(lines)


def export(root, report):
    root.mkdir(parents=True, exist_ok=True)
    save_json(root / "candidates.json", report)
    (root / "candidates.md").write_text(render(report), encoding="utf-8")


def run(args):
    if moment(args.start) >= moment(args.end):
        raise ValueError("start must precede end")
    output = Path(args.output).resolve()
    with lock(output):
        run_id = str(time.time_ns())
        raw = output / "raw" / run_id
        raw.mkdir(parents=True)
        fetch = Fetcher(raw, time.monotonic() + args.time_budget, allowed_url=allowed)
        report = {"schema_version": 1, "run_id": run_id, "generated_at": datetime.now(timezone.utc).isoformat(),
                  "start": args.start, "end": args.end, "published": False, "sources": {}}
        for name, (url, basis) in SOURCES.items():
            try:
                data, _ = fetch.get(url)
                result = release_result(json.loads(data), args.start, args.end) if name == "codex-releases" else feed_result(
                    parse_feed(data)[0], args.start, args.end, basis)
                report["sources"][name] = result
            except Exception as exc:
                report["sources"][name] = {"status": "failed", "error": f"{type(exc).__name__}: {exc}"}
        save_json(raw / "requests.json", fetch.requests)
        export(output / "export", report)
        for name, result in report["sources"].items():
            print(name, result["status"], f"candidates={len(result['items'])}" if result["status"] == "ok" else result["error"])
        print(f"Candidate exports: {output / 'export'}; raw responses remain local-only")
        return int(any(result["status"] != "ok" for result in report["sources"].values()))


def main():
    now = datetime.now(timezone.utc).replace(microsecond=0)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", default=(now - timedelta(days=1)).isoformat())
    parser.add_argument("--end", default=now.isoformat())
    parser.add_argument("--output", default=".audit-data/daily-candidates")
    parser.add_argument("--time-budget", type=int, choices=range(30, 601), default=180)
    args = parser.parse_args()
    raise SystemExit(run(args))


if __name__ == "__main__":
    main()
