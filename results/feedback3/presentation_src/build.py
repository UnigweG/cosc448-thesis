"""Build results/feedback3/presentation.html: inline every img:<path> in template.html as a base64 data URI.

    python3 results/feedback3/presentation_src/build.py

Paths in the template are relative to results/feedback3/. Output is one self-contained file that opens offline.
"""
import base64
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent  # results/feedback3
html = (HERE / "template.html").read_text()

missing = []


def inline(m):
    rel = m.group(1)
    p = ROOT / rel
    if not p.exists():
        missing.append(rel)
        return m.group(0)
    return 'src="data:image/png;base64,' + base64.b64encode(p.read_bytes()).decode() + '"'


out = re.sub(r'src="img:([^"]+)"', inline, html)
if missing:
    sys.exit("missing figures: " + ", ".join(missing))
dest = ROOT / "presentation.html"
dest.write_text(out)
print(f"wrote {dest} ({dest.stat().st_size / 1e6:.1f} MB, {len(re.findall('data:image/png', out))} figures)")
