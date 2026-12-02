import csv
from pathlib import Path

import pytest

import page_extractor

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "listing.html"
HTML = FIXTURE.read_text(encoding="utf-8")
FIELDS = {"title": "h2.title", "url": "a.link@href", "price": ".price"}
BASE = "https://shop.example.com/catalog"


def test_parse_selector():
    assert page_extractor.parse_selector("article.card") == ("article", ("card",), None)
    assert page_extractor.parse_selector("a.link@href") == ("a", ("link",), "href")
    assert page_extractor.parse_selector(".price") == (None, ("price",), None)


def test_extract_records():
    records = page_extractor.extract(HTML, item_selector="article.card", fields=FIELDS)
    assert len(records) == 3
    assert records[0]["title"] == "Alpha Widget"
    assert records[0]["price"] == "$19"
    assert records[2]["price"] == "Out of stock"


def test_relative_links_resolved_against_base_url():
    records = page_extractor.extract(
        HTML, item_selector="article.card", fields=FIELDS, base_url=BASE,
    )
    assert records[0]["url"] == "https://shop.example.com/p/alpha"
    assert records[1]["url"] == "https://shop.example.com/p/beta"
    assert records[2]["url"] == "https://shop.example.com/p/gamma"


def test_missing_field_is_empty_string():
    fields = {"title": "h2.title", "sku": ".sku"}
    records = page_extractor.extract(HTML, item_selector="article.card", fields=fields)
    assert all(row["sku"] == "" for row in records)


def test_non_item_elements_are_ignored():
    records = page_extractor.extract(HTML, item_selector="article.card", fields=FIELDS)
    assert not any("Buy more" in row["title"] for row in records)


def test_item_selector_with_attribute_is_rejected():
    with pytest.raises(ValueError):
        page_extractor.extract(HTML, item_selector="article@href", fields=FIELDS)


def test_parse_fields_rejects_bad_definition():
    with pytest.raises(ValueError):
        page_extractor.parse_fields("title h2.title")


def test_cli_writes_csv(tmp_path):
    out = tmp_path / "items.csv"
    code = page_extractor.main([
        "--html", str(FIXTURE), "--base-url", BASE, "--item", "article.card",
        "--fields", "title=h2.title,url=a.link@href,price=.price", "-o", str(out),
    ])
    assert code == 0
    with open(out, encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 3
    assert list(rows[0]) == ["title", "url", "price"]
    assert rows[0]["url"] == "https://shop.example.com/p/alpha"
