"""Crops a Power BI Desktop window capture to the report page only. Usage: crop_report_page.py in.png out.png
The page background (#F7F7F7 in the report theme) is the largest connected region of that colour; its bounding box is the page."""
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

PAGE_BG = np.array([247, 247, 247])


def crop(src, dst):
    im = Image.open(src).convert("RGB")
    a = np.asarray(im).astype(int)
    mask = (np.abs(a - PAGE_BG).sum(axis=2) <= 3)
    lab, n = ndimage.label(mask)
    if n == 0:
        sys.exit("page background not found")
    sizes = ndimage.sum(mask, lab, range(1, n + 1))
    ys, xs = np.where(lab == int(np.argmax(sizes)) + 1)
    box = (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)
    out = im.crop(box)
    w, h = out.size
    if not 1.6 < w / h < 1.95:  # a 16:9 page; anything else means the capture caught something else
        sys.exit(f"unexpected page shape {w}x{h}")
    out.save(dst, optimize=True)
    print(dst, f"{w}x{h}")


if __name__ == "__main__":
    crop(sys.argv[1], sys.argv[2])
