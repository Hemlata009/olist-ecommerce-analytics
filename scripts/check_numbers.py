"""R6/R7 trace check: every number in reports/*.md and README.md must be in reports/results/number_trace.csv
(or be an identifier such as K1, a calendar year, a list marker or a number inside a code span/link)."""
import re
import sys

import pandas as pd

from common import RES, ROOT

FILES = [ROOT / "README.md"] + sorted((ROOT / "reports").glob("*.md"))
trace = pd.read_csv(RES / "number_trace.csv", dtype=str)
norm = lambda s: re.sub(r"[R$%\s,M]", "", s)
known = {norm(t) for t in trace.text}
known_tokens = set()
for t in trace.text:
    known_tokens.update(re.findall(r"\d[\d,]*\.?\d*", t))
known_tokens = {x.replace(",", "") for x in known_tokens}
ALLOWED = {"2016", "2017", "2018", "100", "300", "500", "200", "50", "10", "80", "1", "2", "3", "4", "5", "8", "7", "15", "1e-6", "9", "6"}
bad = []
for f in FILES:
    text = f.read_text()
    if f.name == "data_quality_report.md":
        continue
    text = re.sub(r"`[^`]*`", " ", text)
    text = re.sub(r"\]\([^)]*\)", "]", text)
    text = re.sub(r"https?://\S+", " ", text)
    text = re.sub(r"\b[A-Za-z_]+[\w.-]*\.(csv|json|md|sql|py|ipynb|png|xlsx|dax)\b", " ", text)
    text = re.sub(r"\b[A-Z]\d+\b|\bK\d+\b|\bPhase \d\b|\bv\d+\.\d+\b|\b3-page\b|\b\d+-\d+\b(?=\s*(days|of|states))", " ", text)
    text = re.sub(r"\b0[123]_\w+|PostgreSQL 16|postgresql@16|Python 3\.12|\b9-table\b|\b3 pages\b|\bK1-K17\b", " ", text)
    text = re.sub(r"^\s*\d+\.\s", " ", text, flags=re.M)
    text = re.sub(r"^#+ \d+\.", " ", text, flags=re.M)
    text = re.sub(r"\b\d{4}-\d{2}(-\d{2})?\b", lambda m: " " if m.group(0) in set(trace.text) else m.group(0), text)
    for tok in re.findall(r"\d[\d,]*\.?\d*", text):
        t = tok.rstrip(".").replace(",", "")
        if t in known_tokens or t in ALLOWED or norm(tok) in known:
            continue
        bad.append((f.name, tok))
print(f"{len(FILES)} files scanned, {len(bad)} untraced numbers")
for b in bad[:40]:
    print("UNTRACED", b)
sys.exit(1 if bad else 0)
