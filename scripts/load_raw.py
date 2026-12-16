from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw" / "billing"
DB_PATH = ROOT / "data" / "warehouse" / "fluxo.duckdb"


def main() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB_PATH))
    con.execute("CREATE SCHEMA IF NOT EXISTS raw")
    for csv in sorted(RAW_DIR.glob("*.csv")):
        table = f"raw.{csv.stem}"
        con.execute(
            f"CREATE OR REPLACE TABLE {table} AS "
            "SELECT *, current_timestamp AS _loaded_at "
            "FROM read_csv(?, header=true)",
            [csv.as_posix()],
        )
        n = con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        print(f"{table}: {n} rows")
    con.close()


if __name__ == "__main__":
    main()
