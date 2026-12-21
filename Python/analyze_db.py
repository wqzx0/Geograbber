"""Read-only, privacy-conscious inspection of GeoGrabber SQLite databases."""

import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys


def quote_identifier(value):
    """Quote SQLite identifiers discovered from the database schema."""
    return '"' + value.replace('"', '""') + '"'


def analyze(path):
    path = Path(path).expanduser().resolve(strict=True)
    if not path.is_file():
        raise ValueError("Database path must be a file")

    # Read-only mode prevents accidental modification or file creation.
    uri = path.as_uri() + "?mode=ro"
    tables = []
    with closing(sqlite3.connect(uri, uri=True, timeout=5)) as conn:
        conn.execute("PRAGMA query_only=ON")
        conn.execute("PRAGMA trusted_schema=OFF")
        names = conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' "
            "AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ).fetchall()
        for (name,) in names:
            quoted = quote_identifier(name)
            columns = conn.execute(f"PRAGMA table_info({quoted})").fetchall()
            count = conn.execute(f"SELECT COUNT(*) FROM {quoted}").fetchone()[0]
            tables.append({
                "name": name,
                "row_count": count,
                "columns": [
                    {
                        "name": column[1],
                        "type": column[2],
                        "not_null": bool(column[3]),
                        "primary_key_order": column[5],
                    }
                    for column in columns
                ],
            })
    # Never include raw observations, coordinates, or device identifiers.
    return {"table_count": len(tables), "tables": tables}


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Inspect a local, authorized SQLite database without exposing its records."
    )
    parser.add_argument("database", type=Path, help="Path to an existing SQLite database")
    parser.add_argument("--json", action="store_true", help="Print a machine-readable report")
    args = parser.parse_args(argv)
    try:
        report = analyze(args.database)
    except (OSError, ValueError, sqlite3.Error) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=True))
    else:
        print("GEOGRABBER | DATABASE STRUCTURE")
        print(f"Tables found: {report['table_count']}")
        for table in report["tables"]:
            print(f"\n{table['name']} — {table['row_count']} row(s)")
            for column in table["columns"]:
                flags = []
                if column["primary_key_order"]:
                    flags.append("PRIMARY KEY")
                if column["not_null"]:
                    flags.append("NOT NULL")
                suffix = f" [{', '.join(flags)}]" if flags else ""
                print(f"  {column['name']} ({column['type'] or 'UNSPECIFIED'}){suffix}")
        print("\nAnalysis complete. No row contents exported.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
