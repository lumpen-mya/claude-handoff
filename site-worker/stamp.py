"""Put a hash of page.css and page.js into their addresses in both pages, so a new page never runs with an old cached file.
wrangler runs this before each deploy; commit the pages if they changed."""
import hashlib
import pathlib
import re

site = pathlib.Path(__file__).resolve().parent.parent / "site"
for page in (site / "index.html", site / "en" / "index.html"):
    html = page.read_text(encoding="utf-8")
    for name in ("page.css", "page.js"):
        tag = hashlib.sha256((site / name).read_bytes()).hexdigest()[:8]
        html, n = re.subn(rf'"((?:\.\./)?{re.escape(name)})(\?v=\w+)?"', rf'"\1?v={tag}"', html)
        assert n == 1, (page, name)
    page.write_text(html, encoding="utf-8")
