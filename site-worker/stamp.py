"""Put a hash of page.css and page.js into their addresses in index.html, so a new page never runs with an old cached file.
wrangler runs this before each deploy; commit index.html if it changed."""
import hashlib
import pathlib
import re

site = pathlib.Path(__file__).resolve().parent.parent / "site"
page = site / "index.html"
html = page.read_text(encoding="utf-8")
for name in ("page.css", "page.js"):
    tag = hashlib.sha256((site / name).read_bytes()).hexdigest()[:8]
    html, n = re.subn(rf'"{re.escape(name)}(\?v=\w+)?"', f'"{name}?v={tag}"', html)
    assert n == 1, name
page.write_text(html, encoding="utf-8")
