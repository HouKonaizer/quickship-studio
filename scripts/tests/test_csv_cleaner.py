import csv
import json
from pathlib import Path

import pytest

import csv_cleaner

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "leads_messy.csv"


def test_normalize_header():
    assert csv_cleaner.normalize_header(" Full Name ") == "full_name"
    assert csv_cleaner.normalize_header("E-mail!") == "e_mail"
    assert csv_cleaner.normalize_header("   ") == "column"


def test_unique_headers():
    assert csv_cleaner.unique_headers(["Email", "email", " EMAIL "]) == [
        "email", "email_2", "email_3",
    ]


def test_clean_cell_collapses_whitespace_and_controls():
    assert csv_cleaner.clean_cell("  Alice\x00  Brown \n") == "Alice Brown"


def test_read_csv_normalizes_headers():
    header, rows = csv_cleaner.read_csv(FIXTURE)
    assert header == ["full_name", "email", "company", "phone"]
    assert len(rows) == 7
    assert rows[0]["email"] == "ALICE@Example.com"


def test_clean_rows_deduplicates_and_reports():
    _, rows = csv_cleaner.read_csv(FIXTURE)
    clean, rejected, stats = csv_cleaner.clean_rows(rows)

    assert stats["input_rows"] == 7
    assert stats["clean_rows"] == 4
    assert stats["rejected_rows"] == 3
    assert [row["email"] for row in clean] == [
        "alice@example.com", "bob@example.com", "dave@example.com", "eve@example.com",
    ]
    assert clean[1]["company"] == "Acme Inc"  # first duplicate wins
    assert sorted(stats["reasons"]) == ["duplicate key", "invalid email", "missing email"]
    assert all("reason" in row for row in rejected)


def test_no_dedupe_option():
    _, rows = csv_cleaner.read_csv(FIXTURE)
    clean, _, stats = csv_cleaner.clean_rows(rows, dedupe=False)
    assert stats["clean_rows"] == 5
    assert clean[2]["company"] == "Globex"


def test_allow_invalid_email_option():
    _, rows = csv_cleaner.read_csv(FIXTURE)
    clean, _, _ = csv_cleaner.clean_rows(rows, require_valid_email=False)
    assert any(row["email"] == "not-an-email" for row in clean)


def test_cli_writes_clean_rejects_and_report(tmp_path):
    out = tmp_path / "clean.csv"
    rejects = tmp_path / "rejects.csv"
    report = tmp_path / "report.json"
    code = csv_cleaner.main([
        str(FIXTURE), "-o", str(out), "--rejects", str(rejects), "--report", str(report),
    ])

    assert code == 0
    with open(out, encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 4
    assert rows[0]["email"] == "alice@example.com"
    assert "reason" not in rows[0]
    assert len(json.loads(report.read_text(encoding="utf-8"))["reasons"]) == 3
    with open(rejects, encoding="utf-8", newline="") as handle:
        assert len(list(csv.DictReader(handle))) == 3


@pytest.mark.parametrize("value,expected", [
    ("A@B.CO", True), ("no-at-sign", False), ("a@b", False), ("", False),
])
def test_email_regex(value, expected):
    assert bool(csv_cleaner.EMAIL_RE.match(value)) is expected
