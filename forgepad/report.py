"""Offline, script-free HTML preview. No source file writes."""
from html import escape
from .core import clean


def preview(proposal):
    title = escape(clean(proposal.path))
    rows = []
    for line in clean(proposal.patch).splitlines():
        css = "plus" if line.startswith("+") else "minus" if line.startswith("-") else ""
        rows.append(f'<div class="{css}">{escape(line) or " "}</div>')
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Forgepad review</title><style>
body{{background:#10151d;color:#edf3fa;font:16px system-ui;margin:5vw auto;max-width:900px;padding:1rem}}
header{{color:#74e5bd;font-weight:bold;letter-spacing:.1em}}pre{{background:#19212d;padding:1rem;overflow:auto;line-height:1.55}}
.plus{{background:#173d35;color:#90f4cb}}.minus{{background:#412632;color:#ffb9be}}
h1{{overflow-wrap:anywhere}}summary{{cursor:pointer}}</style><header>FORGEPAD / REVIEW</header>
<h1>{title}</h1><details open><summary>Proposed changes</summary>
<pre>{''.join(rows)}</pre></details><p>Read-only preview. Approve or reject in Forgepad.</p></html>"""
