"""Python vs SQL (vs DAX replica) reconciliation for K1-K17.

Counts must match exactly, money within 0.01 BRL, ratios and day averages within 1e-6.
Writes reports/results/reconciliation.csv and reconciliation_summary.json; exits 1 on any difference.
"""
import re
import sys
from decimal import Decimal

import numpy as np
import pandas as pd

from common import RES, ROOT, save_df, save_json
import kpis

MONEY = {"revenue", "prior_revenue"}
COUNTS = {"orders", "canceled", "late_orders", "low_reviews", "reviews", "customers", "customers_1plus",
          "customers_2plus", "rank", "r_score", "m_score"}


def tol_for(col):
    return 0.01 if col in MONEY else 0.0 if col in COUNTS else 1e-6


def sql_views(dsn="dbname=olist"):
    import psycopg
    text = (ROOT / "sql" / "kpi_queries.sql").read_text()
    blocks = re.split(r"^-- name: ", text, flags=re.M)[1:]
    out = {}
    with psycopg.connect(dsn) as conn:
        conn.read_only = True
        for b in blocks:
            name, _, rest = b.partition("\n")
            sql = "\n".join(l for l in rest.splitlines() if not l.startswith("--")).strip().rstrip(";")
            with conn.cursor() as cur:
                cur.execute(sql)
                cols = [c.name for c in cur.description]
                rows = [[float(v) if isinstance(v, Decimal) else v for v in r] for r in cur.fetchall()]
            out[name.strip()] = pd.DataFrame(rows, columns=cols)
    return out


def compare(py, other, keys):
    """Returns {col: (rows_other, checksum_other, max_abs_diff, missing_keys)}."""
    if keys:
        m = py.merge(other, on=keys, how="outer", suffixes=("_py", "_ot"), indicator=True)
        missing = int((m._merge != "both").sum())
    else:
        m = pd.concat([py.add_suffix("_py"), other.add_suffix("_ot")], axis=1)
        missing = 0
    res = {}
    for col in [c for c in py.columns if c not in keys]:
        if col + "_ot" not in m or col + "_py" not in m:
            res[col] = (len(other), None, np.inf, missing)
            continue
        a, b = m[col + "_py"], m[col + "_ot"]
        if a.dtype == object or b.dtype == object or a.dtype.kind in "OUS":
            diff = float((a.astype(str) != b.astype(str)).sum())
            chk = b.nunique()
        else:
            a, b = a.astype(float), b.astype(float)
            both_na = a.isna() & b.isna()
            d = (a - b).abs().where(~both_na, 0.0)
            diff = float(np.inf if d.isna().any() else d.max()) if len(d) else 0.0
            chk = float(b.sum())
        res[col] = (len(other), chk, diff, missing)
    return res


def main(use_dax=True):
    py = kpis.compute_all(kpis.load_tables())
    sq = sql_views()
    dx = None
    if use_dax:
        try:
            import dax_replica
            dx = dax_replica.compute_all()
        except ModuleNotFoundError:
            dx = None
    rows = []
    for view, pdf in py.items():
        keys = kpis.KEYS[view]
        rs = compare(pdf, sq[view], keys)
        rd = compare(pdf, dx[view], keys) if dx is not None and view in dx else {}
        for col in [c for c in pdf.columns if c not in keys]:
            tol = tol_for(col)
            n, chk_s, d_s, miss_s = rs[col]
            row = {"kpi": view.split("_")[0].upper(), "view": view, "column": col, "tolerance": tol, "python_rows": len(pdf),
                   "python_checksum": float(pdf[col].sum()) if pdf[col].dtype.kind in "if" else pdf[col].nunique(),
                   "sql_rows": n, "sql_checksum": chk_s, "sql_max_abs_diff": d_s, "sql_unmatched_keys": miss_s}
            ok = d_s <= tol and miss_s == 0 and n == len(pdf)
            if dx is not None:
                if col in rd:
                    n2, chk_d, d_d, miss_d = rd[col]
                    row.update({"dax_rows": n2, "dax_checksum": chk_d, "dax_max_abs_diff": d_d, "dax_unmatched_keys": miss_d})
                    ok = ok and d_d <= tol and miss_d == 0 and n2 == len(pdf)
                else:
                    row.update({"dax_rows": None, "dax_checksum": None, "dax_max_abs_diff": None, "dax_unmatched_keys": None})
                    ok = False
            row["status"] = "match" if ok else "DIFFERENCE"
            rows.append(row)
    df = pd.DataFrame(rows)
    save_df(df, "reconciliation")
    summ = {"kpis_covered": sorted(df.kpi.unique(), key=lambda s: int(s[1:])), "views": int(df.view.nunique()), "columns_compared": len(df),
            "matches": int((df.status == "match").sum()), "differences": int((df.status != "match").sum()), "dax_included": dx is not None}
    save_json(summ, "reconciliation_summary")
    print(summ)
    if summ["differences"]:
        print(df[df.status != "match"].to_string())
        sys.exit(1)


if __name__ == "__main__":
    main(use_dax="--no-dax" not in sys.argv)
