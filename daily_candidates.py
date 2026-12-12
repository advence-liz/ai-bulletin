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
from source_catalog import EXTRA_SOURCES, parse_extra

SOURCES = {
    "openai-news": ("https://openai.com/news/rss.xml", "publication"),
    "simon-willison": ("https://simonwillison.net/atom/everything/", "publication; mixed topics, editorial filtering required"),
    "arxiv-cs-ai": ("https://rss.arxiv.org/rss/cs.AI", "announcement; not first submission"),
    "codex-releases": ("https://api.github.com/repos/openai/codex/releases?per_page=5", "REST published_at"),
    **EXTRA_SOURCES,
}
HOSTS = {urllib.parse.urlsplit(url).hostname for url, _ in SOURCES.values()}
# Additive metadata contract; do not copy arbitrary source bodies into public artifacts.
METADATA_FIELDS = ("source_id", "published_raw", "updated", "date_basis", "announce_type", "work_id",
                   "version", "version_id", "metadata_warnings", "evidence_type", "body_sha256",
                   "abstract", "abstract_status", "published_precision", "source_record")
ARXIV_ID = r"(?:\d{4}\.\d{4,5}|[A-Za-z][A-Za-z0-9.-]*/\d{7})"
ANNOUNCEMENTS = {"new", "cross", "replace", "replace-cross"}


def paper_metadata(row):
    """Identify explicit arXiv work/version only. Announcement is not a submission date."""
    p = urllib.parse.urlsplit(row["url"])
    match = re.fullmatch(r"/(?:abs|pdf)/(" + ARXIV_ID + r")(?:v([1-9]\d*))?(?:\.pdf)?", p.path)
    if p.hostname not in {"arxiv.org", "export.arxiv.org"} or not match:
        return {}
    work, version = match.group(1), match.group(2)
    guid = re.fullmatch(r"oai:arXiv.org:(" + ARXIV_ID + r")(?:v([1-9]\d*))?", row.get("source_id") or "")
    warnings = []
    if guid:
        if guid.group(1) != work or (version and guid.group(2) and version != guid.group(2)):
            warnings.append("arxiv_guid_url_identity_mismatch")
            version = None
        else:
            version = version or guid.group(2)
    kind = row.get("announce_type")
    if kind and kind not in ANNOUNCEMENTS:
        warnings.append("unknown_arxiv_announcement_type")
    return {"work_id": work, "version": int(version) if version else None,
            "version_id": f"{work}v{version}" if version else None, "metadata_warnings": warnings}


def metadata_lines(row):
    lines = []
    if row.get("source_id"):
        lines.append(f"来源 ID：{text(row['source_id'])}")
    if row.get("work_id"):
        lines.append(f"作品／版本：{text(row.get('version_id') or row['work_id'])}；版本未知不推定为 v1")
    if row.get("announce_type"):
        kind = row["announce_type"]
        meaning = {"new": "新稿公告；首次提交时间未核", "cross": "跨分类公告；首次提交时间未核",
                   "replace": "修订公告；实质增量未核", "replace-cross": "跨分类修订公告；实质增量未核"}
        lines.append(f"公告类型：{text(kind)}（{meaning.get(kind, '未知类型，不推定新稿')}）")
    if row.get("date_basis"):
        lines.append(f"日期口径：{text(row['date_basis'])}；原始日期：{text(row.get('published_raw') or '未知')}")
    if row.get('source_record'):
        lines.append(f"公告记录：{text(row['source_record'])}；页面相同不等于同一版本／公告")
    if row.get('published_precision') == 'day':
        lines.append('日期精度：日；按北京阅读日定位，不推定来源时区或精确发布时间')
    if row.get("metadata_warnings"):
        lines.append(f"元数据待核：{text(', '.join(row['metadata_warnings']))}")
    if row.get("abstract_status") == "available" and row.get("abstract"):
        suffix = "（已截取，完整摘要在 JSON）" if len(row["abstract"]) > 400 else ""
        lines.append(f"摘要预览（最多 400 字符）{suffix}：{text(row['abstract'][:400])}")
    elif row.get("abstract_status"):
        lines.append(f"摘要状态：{text(row['abstract_status'])}；不推断正文内容")
    return lines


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
            if row.get('published_precision') == 'day':
                value = row.get('published')
                if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
                    raise ValueError('Calendar date required')
                # This locates a publisher calendar day in the Beijing reading window;
                # it is explicitly not an inferred publication instant or source timezone.
                published = datetime.fromisoformat(value).replace(
                    tzinfo=timezone(timedelta(hours=8))).astimezone(timezone.utc).isoformat()
            else:
                published = timestamp(row.get("published"))
        except (ValueError, TypeError, OverflowError):
            published = None
        if published is None:
            unknown += 1
            continue
        # Work identity is for later grouping, not for dropping version/announcement records.
        record_key = (row["id"], row.get("source_id"), row.get("announce_type"), row["url"])
        if not selected(published, start, end) or record_key in seen:
            continue
        seen.add(record_key)
        item = {"id": row["id"], "url": row["url"], "title": row.get("title", ""),
                "published": published, "published_raw": row.get("published_raw", row.get("published")),
                "updated": row.get("updated"), "source_id": row.get("source_id"),
                "announce_type": row.get("announce_type"),
                "date_basis": row.get('date_basis', basis), "evidence_type": "source_metadata"}
        for field in ('published_precision', 'source_record', 'body_sha256', 'version_id', 'metadata_warnings'):
            if field in row:
                item[field] = row[field]
        if row.get('published_precision') == 'day':
            item['date_basis'] += '; Beijing reading-day bucket only, not a publication timestamp'
        item.update(paper_metadata(row))
        if "work_id" in item:
            item.update({key: row[key] for key in ("abstract", "abstract_status") if key in row})
        items.append(item)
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
            lines += [f"- {text(row['title'])} — {text(row['published'])}", f"  来源：`{row['url'].replace('`', '%60')}`",
                      *[f"  - {line}" for line in metadata_lines(row)]]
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
        deadline = time.monotonic() + args.time_budget
        source_budget = args.time_budget / max(1, len(SOURCES))
        requests = []
        report = {"schema_version": 1, "run_id": run_id, "generated_at": datetime.now(timezone.utc).isoformat(),
                  "start": args.start, "end": args.end, "published": False, "sources": {}}
        for name, (url, basis) in SOURCES.items():
            # Serial, bounded collection: each publisher receives a fair timeout slice,
            # and its own raw directory prevents response filenames from colliding.
            source_raw = raw / name
            source_raw.mkdir()
            fetch = Fetcher(source_raw, min(deadline, time.monotonic() + source_budget), allowed_url=allowed)
            try:
                data, meta = fetch.get(url)
                if name == 'codex-releases':
                    result = release_result(json.loads(data), args.start, args.end)
                else:
                    rows = parse_extra(name, data) if name in EXTRA_SOURCES else parse_feed(data)[0]
                    result = feed_result(rows, args.start, args.end, basis)
                result["request"] = {key: meta[key] for key in
                                     ("url", "final_url", "status", "started_at", "bytes", "sha256") if key in meta}
                report["sources"][name] = result
            except Exception as exc:
                report["sources"][name] = {"status": "failed", "error": f"{type(exc).__name__}: {exc}"}
            requests.extend({'source': name, **request} for request in fetch.requests)
        save_json(raw / "requests.json", requests)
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
