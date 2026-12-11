"""Bounded, read-only source collection and archive reconciliation (Python 3.12+)."""

import argparse
import contextlib
import fcntl
import hashlib
import json
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

HOSTS = {"github.com", "api.github.com", "rss.arxiv.org", "export.arxiv.org", "arxiv.org"}
LIMIT = 8 * 1024 * 1024
ABSTRACT_LIMIT = 12_000


def allowed(url):
    p = urllib.parse.urlsplit(url)
    return p.scheme == "https" and p.hostname in HOSTS and p.port in (None, 443) and not p.username


class Redirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, allowed_url=allowed):
        super().__init__()
        self.allowed_url = allowed_url

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not self.allowed_url(newurl):
            raise ValueError("Redirect outside source allowlist")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class Fetcher:
    def __init__(self, root, deadline, allowed_url=allowed):
        self.root, self.deadline, self.last_arxiv = root, deadline, 0.0
        self.allowed_url = allowed_url
        self.opener = urllib.request.build_opener(Redirect(allowed_url))
        self.requests = []

    def get(self, url):
        if not self.allowed_url(url):
            raise ValueError("URL outside source allowlist")
        if "arxiv.org" in urllib.parse.urlsplit(url).hostname:
            time.sleep(max(0, 3.1 - (time.monotonic() - self.last_arxiv)))
            self.last_arxiv = time.monotonic()
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("Run time budget exhausted")
        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": "SourceAudit/0.1",
                "Accept": "application/atom+xml, application/rss+xml, application/json, */*",
            },
        )
        started = datetime.now(timezone.utc).isoformat()
        with self.opener.open(request, timeout=min(30, remaining)) as response:
            data = bytearray()
            while True:
                if time.monotonic() >= self.deadline:
                    raise TimeoutError("Run time budget exhausted")
                chunk = response.read(65536)
                if not chunk:
                    break
                data.extend(chunk)
                if len(data) > LIMIT:
                    raise ValueError("Response exceeds 8 MiB limit")
            name = f"{len(self.requests):03d}.response"
            (self.root / name).write_bytes(data)
            meta = {
                "url": url,
                "final_url": response.url,
                "status": response.status,
                "started_at": started,
                "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
                "file": name,
                "link": response.headers.get("Link", ""),
            }
            self.requests.append(meta)
            return bytes(data), meta


def identity(url):
    p = urllib.parse.urlsplit(url)
    match = re.search(r"/(?:abs|pdf)/(\d{4}\.\d{4,5})(?:v\d+)?", p.path)
    if p.hostname in {"arxiv.org", "export.arxiv.org"} and match:
        return "arxiv:" + match[1]
    if p.scheme not in {"http", "https"} or not p.hostname:
        return None
    return urllib.parse.urlunsplit(("https", p.hostname, p.path.rstrip("/"), "", ""))


def arxiv_abstract(entry, is_atom, url):
    # arXiv descriptive metadata only; do not export other publishers' page bodies.
    if urllib.parse.urlsplit(url).hostname not in {"arxiv.org", "export.arxiv.org"}:
        return {}
    if is_atom:
        abstract = entry.findtext("{http://www.w3.org/2005/Atom}summary", "").strip()
    else:
        description = entry.findtext("description", "").strip()
        match = re.fullmatch(r"arXiv:\S+\s+Announce Type:\s*\S+\s+Abstract:\s*(.*)", description, re.S)
        abstract = match.group(1).strip() if match else ""
    status = "oversized" if len(abstract) > ABSTRACT_LIMIT else "available" if abstract else "missing"
    return {"abstract_status": status, **({"abstract": abstract} if status == "available" else {})}


def parse_feed(data):
    if re.search(rb"<!\s*(?:DOCTYPE|ENTITY)", data, re.I):
        raise ValueError("DTD and entities are not allowed")
    root = ET.fromstring(data)
    atom = "{http://www.w3.org/2005/Atom}"
    if root.tag not in {atom + "feed", "rss"} or (root.tag == "rss" and root.find("channel") is None):
        raise ValueError("Expected RSS channel or Atom feed")
    entries = root.findall(atom + "entry") if root.tag == atom + "feed" else root.findall("./channel/item")
    rows = []
    for e in entries:
        is_atom = e.tag == atom + "entry"
        prefix = atom if is_atom else ""
        url = None
        if is_atom:
            links = e.findall(atom + "link")
            url = next((x.get("href") for x in links if x.get("rel", "alternate") == "alternate"), None)
        else:
            url = e.findtext("link")
        key = identity(url or "")
        if not key:
            continue
        rows.append(
            {
                "id": key,
                "source_id": e.findtext(prefix + ("id" if is_atom else "guid")),
                "url": url,
                "title": e.findtext(prefix + "title", ""),
                "published": e.findtext(prefix + "published") if is_atom else e.findtext("pubDate"),
                "updated": e.findtext(prefix + "updated") if is_atom else None,
                "announce_type": e.findtext("{http://arxiv.org/schemas/atom}announce_type"),
            }
        )
        rows[-1].update(arxiv_abstract(e, is_atom, url))
    ns = "{http://a9.com/-/spec/opensearch/1.1/}"
    total = root.findtext(ns + "totalResults")
    return rows, {"total": int(total) if total else None}


def moment(value):
    parsed = datetime.fromisoformat(value)
    if len(value) == 10:
        return parsed.replace(tzinfo=timezone.utc)
    if parsed.tzinfo is None:
        raise ValueError("Timestamp must include timezone")
    return parsed.astimezone(timezone.utc)


def in_window(value, start, end):
    return value is not None and moment(start) <= moment(value) < moment(end)


def compare(archive, current, seen, ingested, complete):
    return {
        "archive_complete": complete,
        "archive_ids": sorted(archive),
        "current_feed_ids": sorted(current),
        "archive_not_current_feed": sorted(archive - current),
        "archive_never_seen": sorted(archive - seen),
        "seen_not_ingested": sorted((archive & seen) - ingested),
        "current_feed_not_window_archive": sorted(current - archive),
    }


def load_json(path, default):
    return json.loads(path.read_text()) if path.exists() else default


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    temporary.replace(path)


@contextlib.contextmanager
def lock(root):
    root.mkdir(parents=True, exist_ok=True)
    with (root / ".lock").open("a") as file:
        try:
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError("Another collection owns this output directory") from exc
        try:
            yield
        finally:
            fcntl.flock(file, fcntl.LOCK_UN)


def github(fetch, repo, start, end, pages):
    feed, _ = fetch.get(f"https://github.com/{repo}/releases.atom")
    current, _ = parse_feed(feed)
    rows, complete, stop = [], False, "page_budget"
    url = f"https://api.github.com/repos/{repo}/releases?per_page=100"
    visited = set()
    for _ in range(pages):
        if url in visited:
            stop = "pagination_cycle"
            break
        visited.add(url)
        data, meta = fetch.get(url)
        batch = json.loads(data)
        if not isinstance(batch, list):
            raise ValueError("GitHub releases response is not a list")
        for r in batch:
            if not r["draft"] and not r["prerelease"]:
                rows.append(
                    {
                        "id": identity(r["html_url"]),
                        "source_id": str(r["id"]),
                        "title": r["tag_name"],
                        "url": r["html_url"],
                        "published": r["published_at"],
                        "updated": r["updated_at"],
                    }
                )
        match = re.search(r'<([^>]+)>;\s*rel="next"', meta["link"])
        if not match:
            complete, stop = True, "pagination_end"
            break
        next_url = urllib.parse.urlsplit(match[1])
        if not allowed(match[1]) or next_url.hostname != "api.github.com":
            raise ValueError("Pagination outside GitHub API")
        # Numeric links are never fetched: only their pagination query is used on the configured repository.
        if next_url.path != f"/repos/{repo}/releases" and not re.fullmatch(
            r"/repositories/\d+/releases", next_url.path
        ):
            raise ValueError("Pagination scope changed")
        # GitHub emits numeric repository links; retain the configured repository scope.
        url = urllib.parse.urlunsplit(("https", "api.github.com", f"/repos/{repo}/releases", next_url.query, ""))
    archive = [r for r in rows if in_window(r["published"], start, end)]
    # Atom has no reliable prerelease flag: restrict current IDs to API-confirmed formal releases.
    known_formal = {r["id"] for r in rows}
    scoped_current = [r for r in current if r["id"] in known_formal]
    return (
        scoped_current,
        archive,
        {
            "archive_complete": complete,
            "stop": stop,
            "feed_raw_count": len(current),
            "feed_unconfirmed_ids": sorted({r["id"] for r in current} - known_formal),
            "date_basis": "REST published_at; Atom updated is not publication",
        },
    )


def arxiv(fetch, category, start, end, pages):
    feed, _ = fetch.get(f"https://rss.arxiv.org/rss/{category}")
    current, _ = parse_feed(feed)
    lo, hi = moment(start).strftime("%Y%m%d%H%M"), moment(end).strftime("%Y%m%d%H%M")
    query = f"cat:{category} AND submittedDate:[{lo} TO {hi}]"
    rows, offset, total, complete, stop = [], 0, None, False, "page_budget"
    for _ in range(pages):
        params = urllib.parse.urlencode(
            {
                "search_query": query,
                "sortBy": "submittedDate",
                "sortOrder": "ascending",
                "start": offset,
                "max_results": 100,
            }
        )
        data, _ = fetch.get("https://export.arxiv.org/api/query?" + params)
        batch, metadata = parse_feed(data)
        if metadata["total"] is None:
            raise ValueError("arXiv response lacks totalResults")
        if total is not None and total != metadata["total"]:
            stop = "result_count_changed"
            break
        total = metadata["total"]
        rows.extend(batch)
        offset += len(batch)
        if offset >= total:
            complete, stop = True, "reported_total_reached"
            break
        if not batch:
            stop = "empty_page_before_total"
            break
    return (
        current,
        [r for r in rows if in_window(r["published"], start, end)],
        {
            "archive_complete": complete,
            "stop": stop,
            "query_total": total,
            "fetched_entries": offset,
            "date_basis": "API published/submittedDate; RSS announcement date differs",
            "scope_note": "RSS includes announcements/revisions; API window selects first submission. No claim of equivalent batches.",
        },
    )


def render(report):
    lines = [
        "# 数据源采集与归档对账",
        "",
        f"窗口：`[{report['start']}, {report['end']})` UTC",
        "",
        "单次差集不是历史漏报率。当前 feed 与指定归档窗口不一定同批；只有归档范围查完才标完整。",
        "",
    ]
    for name, result in report["sources"].items():
        lines += [f"## {name}", ""]
        if "error" in result:
            lines += [f"采集失败：{result['error']}", "旧状态保留；不把失败解释成零更新。", ""]
            continue
        lines += [
            f"归档完整：{result['archive_complete']}；停止原因：{result['stop']}",
            f"归档窗口 ID：{len(result['archive_ids'])}；当前范围已确认 feed ID：{len(result['current_feed_ids'])}",
            f"时间口径：{result['date_basis']}",
            "",
        ]
        for key, label in [
            ("archive_not_current_feed", "归档有、当前订阅不可见"),
            ("archive_never_seen", "归档有、自开始记录以来订阅从未见"),
            ("seen_not_ingested", "订阅见过但未入库"),
            ("current_feed_not_window_archive", "订阅有、所查窗口归档无（范围差异也会造成）"),
        ]:
            lines += [f"### {label}：{len(result[key])}", *[f"- `{i}`" for i in result[key]], ""]
        if not result["archive_complete"]:
            lines += ["归档尚未查完，所有差集仅针对已查部分。", ""]
    return "\n".join(lines)


def run(args):
    start, end = args.start, args.end
    if moment(start) >= moment(end):
        raise ValueError("start must be before end")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", args.repo):
        raise ValueError("Invalid repository")
    if not re.fullmatch(r"[A-Za-z]+\.[A-Za-z]+", args.category):
        raise ValueError("Invalid arXiv category")
    root = Path(args.output).resolve()
    with lock(root):
        run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + f"-{time.time_ns()}"
        folder = root / "runs" / run_id
        folder.mkdir(parents=True)
        fetch = Fetcher(folder, time.monotonic() + args.time_budget)
        state = load_json(root / "state.json", {})
        report = {"start": start, "end": end, "run_id": run_id, "sources": {}}
        names = ["github", "arxiv"] if args.source == "all" else [args.source]
        for name in names:
            key = name + ":" + (args.repo if name == "github" else args.category)
            prior = state.get(key, {"seen": {}, "ingested": {}})
            try:
                current, archive, metadata = (
                    github(fetch, args.repo, start, end, args.max_pages)
                    if name == "github"
                    else arxiv(fetch, args.category, start, end, args.max_pages)
                )
                stamp = datetime.now(timezone.utc).isoformat()
                for row in current:
                    prior["seen"].setdefault(row["id"], stamp)
                    prior["ingested"][row["id"]] = row
                result = compare(
                    {r["id"] for r in archive},
                    {r["id"] for r in current},
                    set(prior["seen"]),
                    set(prior["ingested"]),
                    metadata["archive_complete"],
                )
                result.update(metadata)
                result["archive_items"] = archive
                result["feed_items"] = current
                state[key] = prior
                save_json(root / "state.json", state)
                report["sources"][key] = result
            except Exception as exc:
                report["sources"][key] = {"error": f"{type(exc).__name__}: {exc}"}
        save_json(folder / "requests.json", fetch.requests)
        save_json(folder / "report.json", report)
        (folder / "report.md").write_text(render(report))
        print(f"Report: {folder / 'report.md'}")
        for name, result in report["sources"].items():
            print(
                name,
                result.get(
                    "error",
                    f"archive_complete={result['archive_complete']}; archive={len(result['archive_ids'])}; feed={len(result['current_feed_ids'])}",
                )
                if "error" not in result
                else result["error"],
            )
        return 1 if any("error" in r or not r["archive_complete"] for r in report["sources"].values()) else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", choices=["github", "arxiv", "all"], default="all")
    parser.add_argument("--repo", default="cli/cli")
    parser.add_argument("--category", default="cs.AI")
    parser.add_argument("--start", required=True, help="inclusive UTC ISO date or aware timestamp")
    parser.add_argument("--end", required=True, help="exclusive UTC ISO date or aware timestamp")
    parser.add_argument("--max-pages", type=int, choices=range(1, 11), default=3)
    parser.add_argument("--time-budget", type=int, choices=range(30, 601), default=180)
    parser.add_argument("--output", default=".audit-data")
    args = parser.parse_args()
    raise SystemExit(run(args))


if __name__ == "__main__":
    main()
