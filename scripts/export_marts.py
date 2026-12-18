from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "warehouse" / "fluxo.duckdb"
OUT_DIR = ROOT / "data" / "marts"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB_PATH), read_only=True)
    tables = [
        r[0]
        for r in con.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'marts' ORDER BY table_name"
        ).fetchall()
    ]
    for table in tables:
        out = (OUT_DIR / f"{table}.parquet").as_posix()
        con.execute(f"COPY marts.{table} TO '{out}' (FORMAT parquet)")
        n = con.execute(f"SELECT count(*) FROM marts.{table}").fetchone()[0]
        print(f"{table}.parquet: {n} rows")
    con.close()


if __name__ == "__main__":
    main()
