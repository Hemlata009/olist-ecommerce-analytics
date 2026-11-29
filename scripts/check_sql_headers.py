"""R8: every SQL query block must carry a '-- Business question:' header."""
import re
import sys
from common import ROOT

bad = []
total = 0
for f in sorted((ROOT / "sql").glob("*.sql")):
    text = f.read_text()
    blocks = re.split(r"^-- name: ", text, flags=re.M)[1:]
    for b in blocks:
        total += 1
        head = b.split("\n")[1:6]
        if not any(l.startswith("-- Business question:") and len(l) > 25 for l in head):
            bad.append((f.name, b.split("\n")[0]))
    if f.name != "schema.sql" and not blocks:
        bad.append((f.name, "no named queries"))
print(f"{total} queries checked, {len(bad)} without a business-question header")
for x in bad:
    print("MISSING", x)
sys.exit(1 if bad else 0)
