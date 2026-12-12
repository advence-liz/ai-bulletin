"""Verified official-source metadata parsers; publisher bodies never leave this module."""

import hashlib
import json
import re
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import date, datetime
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser

from markdown_it import MarkdownIt

from source_audit import LIMIT, parse_feed

DAY_BASIS = "publisher calendar date; timezone unknown"
MAX_ENTRIES = 2000
EXTRA_SOURCES = {
    "google-blog": ("https://blog.google/rss/", "publication"),
    "nvidia-blog": ("https://blogs.nvidia.com/feed/", "publication"),
    "meta-news": ("https://about.fb.com/feed/", "publication"),
    "deepseek-updates": ("https://api-docs.deepseek.com/updates.md", DAY_BASIS),
    "zcode-updates": ("https://zcode.z.ai/en/changelog", DAY_BASIS),
    "qwen-code-releases": ("https://api.github.com/repos/QwenLM/qwen-code/releases?per_page=5", "REST published_at"),
    "salesforce-investor": ("https://investor.salesforce.com/rss/pressrelease.aspx", "publication"),
    "aws-whats-new": ("https://aws.amazon.com/about-aws/whats-new/recent/feed/", "publication"),
}
# Discovery hints, not claims that every item belongs in every listed column.
SOURCE_COLUMNS = {
    "google-blog": ("software", "models_global", "hardware", "research", "coding_comparison"),
    "nvidia-blog": ("hardware", "software", "industry", "research"),
    "meta-news": ("hardware", "software", "models_global", "industry"),
    "deepseek-updates": ("models_cn", "software", "coding_comparison"),
    "zcode-updates": ("software", "coding_comparison", "models_cn"),
    "qwen-code-releases": ("software", "coding_comparison", "models_cn"),
    "salesforce-investor": ("commercialization", "finance", "industry"),
    "aws-whats-new": ("software", "commercialization", "models_global", "industry"),
}


def _digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _url(value):
    if not isinstance(value, str):
        raise ValueError("Missing source URL")
    try:
        p = urllib.parse.urlsplit(value)
        valid = p.scheme in {"http", "https"} and p.hostname and not p.username and p.port in (None, 80, 443)
    except ValueError as exc:
        raise ValueError("Invalid source URL") from exc
    if not valid:
        raise ValueError("Invalid source URL")
    return value


def _text(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Missing source identity or title")
    return value.strip()


def _date_warnings(value, rest=False):
    if value is None or value == "":
        return ["missing_publication_date"]
    if not isinstance(value, str):
        raise ValueError("Publication date must be a string or null")
    try:
        parsed = datetime.fromisoformat(value) if rest else parsedate_to_datetime(value)
        if parsed.tzinfo is None:
            raise ValueError("Timezone unknown")
    except (TypeError, ValueError, OverflowError):
        if rest:
            raise ValueError("Invalid REST publication timestamp") from None
        return ["unrecognized_publication_date"]
    return []


def _feed(name, data):
    rows, _ = parse_feed(data)  # Existing DTD/entity rejection is mandatory.
    root = ET.fromstring(data)
    entries = root.findall("{http://www.w3.org/2005/Atom}entry") if root.tag.endswith("}feed") else root.findall("./channel/item")
    if len(entries) > MAX_ENTRIES or len(rows) != len(entries):
        raise ValueError("Oversized or invalid feed entries")
    result = []
    for row in rows:
        item = {key: row.get(key) for key in ("id", "title", "url", "published", "source_id", "updated")}
        item["title"] = _text(item["title"])
        _url(item["url"])
        item.update(published_raw=item["published"], date_basis=EXTRA_SOURCES[name][1],
                    metadata_warnings=_date_warnings(item["published"]))
        result.append(item)
    return result


def parse_releases(data, repo):
    """Validate repository-bound REST releases and retain only public stable metadata."""
    entries = json.loads(data)
    if not isinstance(entries, list) or len(entries) > MAX_ENTRIES:
        raise ValueError("Expected bounded release array")
    result = []
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("Expected release object")
        if type(entry.get("draft")) is not bool or type(entry.get("prerelease")) is not bool:
            raise ValueError("Missing boolean release visibility")
        release_id = entry.get("id")
        if type(release_id) is not int or release_id <= 0:
            raise ValueError("Missing numeric release identity")
        tag = _text(entry.get("tag_name"))
        url = _url(entry.get("html_url"))
        p = urllib.parse.urlsplit(url)
        expected = f"/{repo}/releases/tag/{urllib.parse.quote(tag, safe='')}"
        if p.scheme != "https" or p.hostname != "github.com" or p.path != expected or p.query or p.fragment:
            raise ValueError("Release URL does not match repository and tag")
        title = _text(entry.get("name") or tag)
        body = entry.get("body")
        if body is not None and not isinstance(body, str):
            raise ValueError("Invalid release body")
        published = entry.get("published_at")
        warnings = _date_warnings(published, rest=True)
        if entry["draft"] or entry["prerelease"]:
            continue
        result.append({"id": url, "source_id": str(release_id), "source_record": f"{repo}:release:{release_id}",
                       "title": title, "url": url, "published": published, "published_raw": published,
                       "date_basis": "REST published_at", "version_id": tag,
                       "body_sha256": _digest(body) if body is not None else None, "metadata_warnings": warnings})
    return result


def _day_row(name, title, day, record, section, url=None):
    day = date.fromisoformat(day).isoformat()
    return {"id": f"{name}:{record}", "source_id": record, "source_record": record,
            "title": _text(title), "url": _url(url or EXTRA_SOURCES[name][0]),
            "published": day, "published_raw": day, "published_precision": "day",
            "date_basis": DAY_BASIS, "body_sha256": _digest(section)}


def _deepseek(text):
    tokens = MarkdownIt("commonmark").parse(text)
    headings = [(i, token) for i, token in enumerate(tokens) if token.type == "heading_open" and token.tag == "h2"]
    if not headings or len(headings) > MAX_ENTRIES:
        raise ValueError("Expected bounded dated Markdown sections")
    lines = text.splitlines(keepends=True)
    result, seen = [], set()
    for number, (i, token) in enumerate(headings):
        match = re.fullmatch(r"Date: (\d{4}-\d{2}-\d{2})", tokens[i + 1].content)
        if not match:
            raise ValueError("Unexpected changelog heading")
        day = match[1]
        if day in seen:
            raise ValueError("Duplicate changelog date identity")
        seen.add(day)
        end_index = headings[number + 1][0] if number + 1 < len(headings) else len(tokens)
        end_line = headings[number + 1][1].map[0] if number + 1 < len(headings) else len(lines)
        titles = [tokens[j + 1].content for j in range(i + 1, end_index)
                  if tokens[j].type == "heading_open" and tokens[j].tag == "h3"]
        if not titles:
            raise ValueError("Dated section has no release title")
        section = "".join(lines[token.map[0]:end_line])
        result.append(_day_row("deepseek-updates", "; ".join(titles), day, day, section))
    return result


class _Node:
    def __init__(self, tag, attrs, parent, start):
        self.tag, self.attrs, self.parent, self.start = tag, dict(attrs), parent, start
        self.end, self.children = None, []

    def descendants(self):
        for child in self.children:
            if isinstance(child, _Node):
                yield child
                yield from child.descendants()

    def text(self):
        return "".join(child.text() if isinstance(child, _Node) else child for child in self.children)


class _HTML(HTMLParser):
    VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}

    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.original = text
        self.lines = [0]
        for line in text.splitlines(keepends=True):
            self.lines.append(self.lines[-1] + len(line))
        self.root = _Node("root", [], None, 0)
        self.stack, self.count = [self.root], 0

    def position(self):
        line, column = self.getpos()
        return self.lines[line - 1] + column

    def handle_starttag(self, tag, attrs):
        self.count += 1
        if self.count > 100_000 or len(self.stack) > 200:
            raise ValueError("HTML structure exceeds limits")
        node = _Node(tag, attrs, self.stack[-1], self.position())
        self.stack[-1].children.append(node)
        if tag not in self.VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in self.VOID:
            self.stack.pop().end = self.position() + len(self.get_starttag_text())

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                # Close offsets preserve exact original card markup for hashing.
                end = self.original.find(">", self.position())
                if end < 0:
                    raise ValueError("Unclosed release markup")
                self.stack[i].end = end + 1
                self.stack = self.stack[:i]
                break

    def handle_data(self, data):
        if not any(node.tag in {"script", "style"} for node in self.stack):
            self.stack[-1].children.append(data)


def _zcode(text):
    parser = _HTML(text)
    parser.feed(text)
    parser.close()
    headings = [(node, re.fullmatch(r"Release v(\S+)", node.text().strip()))
                for node in parser.root.descendants() if node.tag == "h2"]
    headings = [(node, match) for node, match in headings if match]
    if not headings or len(headings) > MAX_ENTRIES:
        raise ValueError("Expected bounded ZCode release headings")
    result, seen = [], set()
    months = {month: i for i, month in enumerate(("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"), 1)}
    for heading, version_match in headings:
        card = heading.parent
        while card is not None:
            nodes = list(card.descendants())
            dates = [node.text().strip() for node in nodes if node.tag == "span" and node.text().strip().startswith("Released ")]
            if dates and any(node.tag == "article" for node in nodes):
                break
            card = card.parent
        if card is None or card.end is None or len(dates) != 1:
            raise ValueError("Release has no unique closed dated card")
        if sum(node is h for node in card.descendants() for h, _ in headings) != 1:
            raise ValueError("Ambiguous release card")
        match = re.fullmatch(r"Released ([A-Z][a-z]{2}) (\d{1,2}), (\d{4})", dates[0])
        if not match or match[1] not in months:
            raise ValueError("Invalid publisher release date")
        day = date(int(match[3]), months[match[1]], int(match[2])).isoformat()
        version = version_match[1]
        record = f"v{version}:{day}"
        if record in seen:
            raise ValueError("Duplicate release identity")
        seen.add(record)
        anchor = heading.attrs.get("id") or card.attrs.get("id")
        url = EXTRA_SOURCES["zcode-updates"][0]
        if anchor:
            url += "#" + urllib.parse.quote(anchor, safe="-._~")
        row = _day_row("zcode-updates", heading.text(), day, record, text[card.start:card.end], url)
        row["version_id"] = version
        result.append(row)
    return result


def parse_extra(name, data):
    """Parse a verified source into metadata rows, rejecting unexpected structures."""
    if name not in EXTRA_SOURCES:
        raise ValueError("Unknown extra source")
    if not isinstance(data, bytes) or len(data) > LIMIT:
        raise ValueError("Expected response bytes within 8 MiB")
    if name == "qwen-code-releases":
        return parse_releases(data, "QwenLM/qwen-code")
    if name == "deepseek-updates":
        return _deepseek(data.decode("utf-8"))
    if name == "zcode-updates":
        return _zcode(data.decode("utf-8"))
    return _feed(name, data)
