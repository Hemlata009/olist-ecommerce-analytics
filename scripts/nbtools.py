"""Build notebooks from (kind, source) cell lists."""
import nbformat as nbf
from pathlib import Path


def build(path, cells):
    nb = nbf.v4.new_notebook()
    nb.metadata["kernelspec"] = {"display_name": "Python 3", "language": "python", "name": "python3"}
    nb.cells = [
        nbf.v4.new_markdown_cell(s.strip()) if k == "md" else nbf.v4.new_code_cell(s.strip())
        for k, s in cells
    ]
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    nbf.write(nb, path)
