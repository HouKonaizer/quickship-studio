# -*- coding: utf-8 -*-
"""Extract structured records (title, link, price...) from a listing page to CSV.

Standard library only. Two modes:

    # offline demo, no internet needed
    python page_extractor.py --html fixtures/listing.html \
        --base-url https://shop.example.com \
        --item "article.card" \
        --fields "title=h2.title,url=a.link@href,price=.price" \
        --output items.csv

    # live pages (robots.txt is checked automatically)
    python page_extractor.py --url "https://shop.example.com/items?page={page}" \
        --pages 3 --item "article.card" \
        --fields "title=h2.title,url=a.link@href,price=.price"

Selector syntax: tag.class1.class2[@attribute]; tag and classes are optional
(e.g. "h2.title", ".price", "a@href"). Only direct class/tag matching is used —
deliberately simple, readable and easy to adapt per client.
"""
from __future__ import annotations

import argparse
import csv
import re
import time
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin
from urllib.request import Request, urlopen

USER_AGENT = "QuickShipDemoBot/1.0 (+portfolio demo; contact: quickship.freelance@gmail.com)"
VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input",
             "link", "meta", "param", "source", "track", "wbr"}


class Node:
    __slots__ = ("tag", "attrs", "classes", "text", "children")

    def __init__(self, tag: str = "#root", attrs: dict[str, str | None] | None = None):
        self.tag = tag
        self.attrs = attrs or {}
        self.classes = set((self.attrs.get("class") or "").split())
        self.text = ""
        self.children: list[Node] = []


class TreeParser(HTMLParser):
    """Builds a small DOM: nodes with tag, attributes, text and children."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Node()
        self.stack = [self.root]

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        node = Node(tag, dict(attrs))
        self.stack[-1].children.append(node)
        if tag not in VOID_TAGS:
            self.stack.append(node)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.stack[-1].children.append(Node(tag, dict(attrs)))

    def handle_endtag(self, tag: str) -> None:
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return

    def handle_data(self, data: str) -> None:
        for node in self.stack:
            node.text += data


def parse_selector(spec: str) -> tuple[str | None, tuple[str, ...], str | None]:
    """'article.card@href' -> ('article', ('card',), 'href')."""
    selector, sep, attribute = spec.partition("@")
    parts = selector.strip().split(".")
    tag = parts[0].strip().lower() or None
    classes = tuple(c for c in (p.strip() for p in parts[1:]) if c)
    if not tag and not classes:
        raise ValueError(f"empty selector: {spec!r}")
    return tag, classes, (attribute.strip() or None) if sep else None


def matches(node: Node, selector: tuple[str | None, tuple[str, ...], str | None]) -> bool:
    tag, classes, _ = selector
    return (tag is None or node.tag == tag) and all(c in node.classes for c in classes)


def walk(node: Node):
    yield node
    for child in node.children:
        yield from walk(child)


def first_match(node: Node, selector: tuple[str | None, tuple[str, ...], str | None]) -> Node | None:
    return next((candidate for candidate in walk(node) if matches(candidate, selector)), None)


def extract(
    html: str,
    *,
    item_selector: str,
    fields: dict[str, str],
    base_url: str | None = None,
) -> list[dict[str, str]]:
    """Extract one record per matching item element, in document order."""
    item = parse_selector(item_selector)
    if item[2]:
        raise ValueError("item selector must not contain @attribute")
    compiled = {name: parse_selector(spec) for name, spec in fields.items()}

    parser = TreeParser()
    parser.feed(html)
    parser.close()

    records = []
    for element in walk(parser.root):
        if not matches(element, item):
            continue
        record: dict[str, str] = {}
        for name, selector in compiled.items():
            found = first_match(element, selector)
            if found is None:
                record[name] = ""
            elif selector[2]:
                value = found.attrs.get(selector[2]) or ""
                if selector[2] in ("href", "src") and base_url:
                    value = urljoin(base_url, value)
                record[name] = value
            else:
                record[name] = re.sub(r"\s+", " ", found.text).strip()
        records.append(record)
    return records


def robots_allowed(url: str) -> bool:
    """Return True when robots.txt permits this URL (or is unreachable)."""
    from urllib.robotparser import RobotFileParser

    robots_url = urljoin(url, "/robots.txt")
    parser = RobotFileParser()
    try:
        with urlopen(Request(robots_url, headers={"User-Agent": USER_AGENT}), timeout=10) as response:
            parser.parse(response.read().decode("utf-8", "replace").splitlines())
    except Exception:
        return True  # no robots.txt / offline — caller still controls the target
    return parser.can_fetch(USER_AGENT, url)


def fetch(url: str) -> str:
    if not robots_allowed(url):
        raise RuntimeError(f"robots.txt disallows fetching {url}")
    with urlopen(Request(url, headers={"User-Agent": USER_AGENT}), timeout=15) as response:
        return response.read().decode("utf-8", "replace")


def write_csv(path: str | Path, records: list[dict[str, str]]) -> None:
    fields = list(records[0].keys()) if records else ["value"]
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(records)


def parse_fields(raw: str) -> dict[str, str]:
    fields = {}
    for part in raw.split(","):
        name, sep, spec = part.partition("=")
        if not sep or not name.strip() or not spec.strip():
            raise ValueError(f"bad field definition {part!r}; expected name=selector")
        fields[name.strip()] = spec.strip()
    return fields


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--html", help="local HTML file (offline demo)")
    source.add_argument("--url", help="URL; use {page} with --pages for pagination")
    parser.add_argument("--pages", type=int, default=1, help="number of pages to fetch")
    parser.add_argument("--delay", type=float, default=1.0, help="seconds between pages")
    parser.add_argument("--base-url", help="base URL for resolving relative links")
    parser.add_argument("--item", required=True, help='item selector, e.g. "article.card"')
    parser.add_argument("--fields", required=True, help="name=selector pairs, comma-separated")
    parser.add_argument("-o", "--output", default="items.csv", help="output CSV")
    args = parser.parse_args(argv)

    try:
        fields = parse_fields(args.fields)
        records: list[dict[str, str]] = []
        if args.html:
            html = Path(args.html).read_text(encoding="utf-8")
            records = extract(html, item_selector=args.item, fields=fields, base_url=args.base_url)
        else:
            for page in range(1, max(args.pages, 1) + 1):
                url = args.url.replace("{page}", str(page))
                if page > 1:
                    time.sleep(max(args.delay, 0))
                page_records = extract(
                    fetch(url), item_selector=args.item, fields=fields,
                    base_url=args.base_url or url,
                )
                print(f"page {page}: {len(page_records)} records")
                records.extend(page_records)
    except (ValueError, RuntimeError, OSError) as exc:
        parser.error(str(exc))

    write_csv(args.output, records)
    print(f"Done: {len(records)} records -> {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
