from __future__ import annotations

import argparse
import csv
from datetime import date
from pathlib import Path
import sys

from .config import missing_env, load_config
from .snowflake_client import ping as sf_ping, ensure_table, upsert_prices



def cmd_ping(_args: argparse.Namespace) -> int:
    miss = missing_env()
    if miss:
        print("NOT READY - missing env:", ", ".join(miss))
        return 2

    cfg = load_config()
    ok = sf_ping(cfg)
    print("OK" if ok else "ERROR")
    return 0 if ok else 1


def cmd_init_db(_args: argparse.Namespace) -> int:
    miss = missing_env()
    if miss:
        print("NOT READY - missing env:", ", ".join(miss))
        return 2

    cfg = load_config()
    ensure_table(cfg)
    print(f"Table ensured: {cfg.database}.{cfg.schema}.BOND_PRICES")
    return 0




def cmd_sample_csv(args: argparse.Namespace) -> int:
    out = Path(args.output)
    rows = [
        {"security_id": "BOND_001", "price_date": "2026-01-14", "clean_price": "101.25", "ytm": "0.052", "source": "manual"},
        {"security_id": "BOND_001", "price_date": "2026-01-15", "clean_price": "101.10", "ytm": "0.053", "source": "manual"},
        {"security_id": "BOND_002", "price_date": "2026-01-15", "clean_price": "99.80",  "ytm": "0.061", "source": "manual"},
    ]

    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    print(f"Wrote sample csv -> {out}")
    return 0


def cmd_load_csv(args: argparse.Namespace) -> int:
    csv_path = Path(args.csv_path)
    if not csv_path.exists():
        print(f"File not found: {csv_path}")
        return 2

    # For now: validate + preview (and optional dry-run). Real load is later.
    with csv_path.open("r", newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        rows = list(r)

    if not rows:
        print("No rows found.")
        return 2

    required_cols = {"security_id", "price_date", "clean_price", "ytm"}
    if not required_cols.issubset(set(rows[0].keys())):
        print("CSV missing required cols. Need:", ", ".join(sorted(required_cols)))
        print("Found:", ", ".join(rows[0].keys()))
        return 2

    print(f"Read {len(rows)} rows from {csv_path}")
    print("First row preview:", rows[0])

    if args.dry_run:
        print("DRY RUN - not writing to Snowflake.")
        return 0

    miss = missing_env()
    if miss:
        print("NOT READY - missing env:", ", ".join(miss))
        return 2

    # Placeholder for actual insert/merge (next step)
    cfg = load_config()
    ensure_table(cfg)
    n = upsert_prices(cfg, csv_path)
    print(f"Loaded {n} rows into {cfg.database}.{cfg.schema}.BOND_PRICES")
    return 0



def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="sf-plc", description="Snowflake Price Load CLI (sf-PLC)")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("ping", help="Check env + run SELECT 1 in Snowflake")
    sp.set_defaults(func=cmd_ping)

    si = sub.add_parser("init-db", help="Create/ensure target table in Snowflake")
    si.set_defaults(func=cmd_init_db)

    ss = sub.add_parser("sample-csv", help="Generate a small sample prices CSV")
    ss.add_argument("-o", "--output", default="sample_prices.csv")
    ss.set_defaults(func=cmd_sample_csv)

    sl = sub.add_parser("load-csv", help="Validate/preview CSV and optionally prep Snowflake table")
    sl.add_argument("csv_path")
    sl.add_argument("--dry-run", action="store_true", help="Validate only; do not write to Snowflake")
    sl.set_defaults(func=cmd_load_csv)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
