"""Copy the star schema to powerbi/data/ and add rfm_customer.csv (precomputed, see decision on RFM in Power BI)."""
import shutil

import kpis
from common import PROC, ROOT, TABLES

OUT = ROOT / "powerbi" / "data"
OUT.mkdir(parents=True, exist_ok=True)
for n in TABLES:
    shutil.copyfile(PROC / f"{n}.csv", OUT / f"{n}.csv")
r = kpis.rfm(kpis.load_tables())
r["last_purchase"] = r.last_purchase.dt.strftime("%Y-%m-%d %H:%M:%S")
r[["customer_unique_id", "last_purchase", "frequency", "monetary", "r_score", "f_bucket", "m_score", "segment"]].to_csv(OUT / "rfm_customer.csv", index=False)
print("exported", len(TABLES) + 1, "files to", OUT)
