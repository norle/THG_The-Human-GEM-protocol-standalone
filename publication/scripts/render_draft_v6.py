"""Build the standalone manuscript review with Pandoc and the rendered SVGs."""

import argparse
import re
import subprocess
from base64 import b64encode
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANUSCRIPT = ROOT / "publication/manuscript"
STYLE = """
body { margin:auto; width:min(92%,860px); padding-bottom:6rem; color:#15344a;
       font:17px/1.58 "Liberation Sans",Arial,sans-serif }
nav { display:flex; flex-wrap:wrap; gap:.3em 1em; font-size:15px; position:sticky;
      top:0; background:white; z-index:1; border-bottom:1px solid #cedde4;
      padding:12px 0 }
a,h2 { color:#006d65 }
h1,h2,h3 { line-height:1.28; margin:1.6em 0 .7em }
blockquote { margin:1em 0; border-left:3px solid #006d65; padding-left:1.3em;
             font-size:15px }
figure { margin:2.6em 0; break-inside:avoid }
img { width:100%; height:auto }
figure,h2 { scroll-margin-top:7rem }
figcaption { font-size:16px; line-height:1.45; margin:12px auto; color:#254766 }
figcaption strong:first-child { display:block; color:#15344a; margin-bottom:4px }
.table,math[display=block] { overflow:auto }
table { border-collapse:collapse; font-size:14px; line-height:1.5 }
td,th { padding:.5em .9em; border-bottom:1px solid #cfdddc }
td:first-child,th:first-child { position:sticky; left:0; min-width:9em;
                               background:#edf6f5 }
code { font:inherit; font-size:.94em; background:#f2f6f7; overflow-wrap:anywhere }
hr { border:0; border-bottom:1px solid #d5e0e7; margin:2.7em 0 }
@media print {
    nav { display:none }
    body { font-size:11pt }
    table { font-size:6pt }
    td,th { padding:1px }
    .table { overflow:visible }
}
"""


def embed(path, mime):
    payload = b64encode((MANUSCRIPT / path).read_bytes()).decode()
    return f"data:{mime};base64,{payload}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--draft", choices=("v6", "v7"), default="v6")
    draft = parser.parse_args().draft
    source = (MANUSCRIPT / f"draft-{draft}.md").read_text()
    # Omit workspace navigation in a portable review copy.
    source = re.sub(r"^> \[Reference checksums .*\n", "", source, flags=re.M)
    body = subprocess.check_output(
        [
            "pandoc",
            "-f",
            "markdown-implicit_figures-smart+lists_without_preceding_blankline",
            "-t",
            "html5",
            "--mathml",
            "--wrap=none",
        ],
        input=source,
        text=True,
    )
    paths = re.findall(r"!\[Figure \d\..*?\]\((.*?)\)", source)
    assert len(paths) == 5
    links = ['<a href="#abstract">Abstract</a>', '<a href="#results">Results</a>']
    for i, path in enumerate(paths, 1):
        assert f"fig{i}-" in path and body.count(f'src="{path}"') == 1
        links.append(f'<a href="#fig{i}">Figure {i}</a>')
        body = body.replace(f'src="{path}"', f'src="{embed(path, "image/svg+xml")}"')
    links.append('<a href="#discussion">Discussion</a>')
    body, count = re.subn(
        r"<p>(<img [^>]+>)</p>\s*<p>(<strong>Figure (\d)\..*?)</p>",
        r'<figure id="fig\3">\1<figcaption>\2</figcaption></figure>',
        body,
    )
    assert count == len(paths)
    for name in re.findall(r'href="(supplementary-data-s\d+.csv)"', body):
        body = body.replace(
            f'href="{name}"', f'download="{name}" href="{embed(name, "text/csv")}"'
        )
    body = body.replace("<table>", '<div class="table"><table>').replace(
        "</table>", "</table></div>"
    )
    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>THG manuscript review</title><style>{STYLE}</style></head>
<body><nav><b>THG</b>{"".join(links)}</nav><main>{body}</main></body></html>"""
    filename = "thg-review.html" if draft == "v6" else f"thg-review-{draft}.html"
    out = ROOT / "build" / filename
    out.parent.mkdir(exist_ok=True)
    out.write_text(html)


if __name__ == "__main__":
    main()
