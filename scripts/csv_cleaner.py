# -*- coding: utf-8 -*-
"""Clean a messy lead/export CSV and write clean rows, rejects and a JSON report.

Standard library only.

Examples:
    python csv_cleaner.py leads_messy.csv -o leads_clean.csv
    python csv_cleaner.py leads_messy.csv --key email --no-dedupe
    python csv_cleaner.py leads_messy.csv -o clean.csv --rejects bad.csv --report report.json

Output columns: normalized headers (lowercase, underscores), values trimmed,
emails lowercased, duplicate keys removed (first row wins). Rows with a missing
or invalid key are written to the rejects file with a "reason" column.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def normalize_header(name: str) -> str:
    """' Full Name ' -> 'full_name'."""
    result = re.sub(r"[^a-z0-9]+", "_", (name or "").strip().lower()).strip("_")
    return result or "column"


def unique_headers(names: list[str]) -> list[str]:
    """Make normalized header names unique: a, a_2, a_3 ..."""
    seen: dict[str, int] = {}
    result = []
    for name in names:
        base = normalize_header(name)
        seen[base] = seen.get(base, 0) + 1
        result.append(base if seen[base] == 1 else f"{base}_{seen[base]}")
    return result


def clean_cell(value: str | None) -> str:
    """Strip control characters, collapse whitespace, trim edges."""
    text = CONTROL_RE.sub("", value or "")
    return re.sub(r"\s+", " ", text).strip()


def normalize_email(value: str) -> str:
    return clean_cell(value).lower().rstrip(".")


def read_csv(path: str | Path) -> tuple[list[str], list[dict[str, str]]]:
    with open(path, encoding="utf-8-sig", newline="") as handle:
        sample = handle.read(4096)
        handle.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        except csv.Error:
            dialect = csv.excel
        reader = csv.reader(handle, dialect)
        try:
            raw_header = next(reader)
        except StopIteration:
            return [], []
        header = unique_headers(raw_header)
        rows = []
        for raw in reader:
            if not any(cell.strip() for cell in raw):
                continue
            padded = raw + [""] * (len(header) - len(raw))
            rows.append(dict(zip(header, (clean_cell(v) for v in padded[: len(header)]))))
        return header, rows


def write_csv(path: str | Path, rows: list[dict[str, str]], fields: list[str]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def clean_rows(
    rows: list[dict[str, str]],
    *,
    key: str = "email",
    dedupe: bool = True,
    require_valid_email: bool = True,
) -> tuple[list[dict[str, str]], list[dict[str, str]], dict[str, int | list[str]]]:
    """Return (clean_rows, rejected_rows, stats). Input order is preserved."""
    clean: list[dict[str, str]] = []
    rejected: list[dict[str, str]] = []
    seen: set[str] = set()
    reasons: list[str] = []

    for row in rows:
        item = dict(row)
        value = item.get(key, "")
        if key == "email":
            value = normalize_email(value)
            item[key] = value

        reason = ""
        if not value:
            reason = f"missing {key}"
        elif require_valid_email and key == "email" and not EMAIL_RE.match(value):
            reason = "invalid email"
        elif dedupe and value.lower() in seen:
            reason = "duplicate key"

        if reason:
            reasons.append(reason)
            item["reason"] = reason
            rejected.append(item)
            continue

        if dedupe:
            seen.add(value.lower())
        clean.append(item)

    stats: dict[str, int | list[str]] = {
        "input_rows": len(rows),
        "clean_rows": len(clean),
        "rejected_rows": len(rejected),
        "reasons": reasons,
    }
    return clean, rejected, stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("input", help="input CSV file")
    parser.add_argument("-o", "--output", default="clean.csv", help="clean CSV output")
    parser.add_argument("--rejects", default="rejects.csv", help="CSV with rejected rows")
    parser.add_argument("--report", default="report.json", help="JSON summary")
    parser.add_argument("--key", default="email", help="column used for validation/dedupe")
    parser.add_argument("--no-dedupe", action="store_true", help="keep duplicate keys")
    parser.add_argument("--allow-invalid-email", action="store_true")
    args = parser.parse_args(argv)

    header, rows = read_csv(args.input)
    if not header:
        parser.error("input CSV has no header row")

    clean, rejected, stats = clean_rows(
        rows,
        key=normalize_header(args.key),
        dedupe=not args.no_dedupe,
        require_valid_email=not args.allow_invalid_email,
    )
    clean_fields = list(rows[0].keys()) if rows else [normalize_header(args.key)]
    write_csv(args.output, clean, clean_fields)
    write_csv(args.rejects, rejected, clean_fields + (["reason"] if rejected else []))

    report = dict(stats)
    report["output"] = str(args.output)
    report["rejects"] = str(args.rejects)
    Path(args.report).write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(
        f"Done: {stats['clean_rows']} clean / {stats['rejected_rows']} rejected "
        f"of {stats['input_rows']} rows -> {args.output}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
