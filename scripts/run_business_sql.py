"""Run sql/business_analysis.sql read-only and save each result to reports/results/sql_<name>.csv."""
import re
from decimal import Decimal

import pandas as pd
import psycopg

from common import ROOT, RES


def main():
    text = (ROOT / "sql" / "business_analysis.sql").read_text()
    blocks = re.split(r"^-- name: ", text, flags=re.M)[1:]
    with psycopg.connect("dbname=olist") as conn:
        conn.read_only = True
        for b in blocks:
            name, _, rest = b.partition("\n")
            sql = "\n".join(l for l in rest.splitlines() if not l.startswith("--")).strip().rstrip(";")
            cur = conn.execute(sql)
            cols = [c.name for c in cur.description]
            rows = [[float(v) if isinstance(v, Decimal) else v for v in r] for r in cur.fetchall()]
            pd.DataFrame(rows, columns=cols).to_csv(RES / f"sql_{name.strip()}.csv", index=False)
            print(f"{name.strip():40s} {len(rows)} rows")


if __name__ == "__main__":
    main()
