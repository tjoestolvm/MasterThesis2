"""Shared look for the extra report pages (parameter overview, optimum by price): the same
colour tokens and table style as economic_report.html, light and dark."""
import html as _html

STYLE = """
:root {
  --bg: #f4f5f2; --surface: #ffffff; --surface-2: #f0f1ed; --ink: #161614; --muted: #5e5d58;
  --line: #dddcd6; --grid: #ebeae5; --accent: #1f5f99; --pos: #0b7a45; --neg: #b42318; --warn: #9a5b00;
  --head: #1c2a36; --head-ink: #ffffff; --lane: #f3f3ef; --opt: #111111;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    --bg: #121311; --surface: #1b1c1a; --surface-2: #232421; --ink: #ecebe6; --muted: #a3a29b;
    --line: #34352f; --grid: #2a2b27; --accent: #6aa8e8; --pos: #4cc38a; --neg: #f07a6e; --warn: #e3a54a;
    --head: #2a3a48; --head-ink: #ffffff; --lane: #222320; --opt: #ffffff;
  }
}
:root[data-theme="dark"] {
  --bg: #121311; --surface: #1b1c1a; --surface-2: #232421; --ink: #ecebe6; --muted: #a3a29b;
  --line: #34352f; --grid: #2a2b27; --accent: #6aa8e8; --pos: #4cc38a; --neg: #f07a6e; --warn: #e3a54a;
  --head: #2a3a48; --head-ink: #ffffff; --lane: #222320; --opt: #ffffff;
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--bg); color: var(--ink); font: 15px/1.5 "Segoe UI", system-ui, -apple-system, Arial, sans-serif; }
main { max-width: 1440px; margin: 0 auto; padding: 0 24px 48px; }
header.top { position: sticky; top: 0; z-index: 10; background: var(--bg); border-bottom: 1px solid var(--line); padding: 14px 0 12px; }
.top-inner { max-width: 1440px; margin: 0 auto; padding: 0 24px; display: flex; flex-wrap: wrap; align-items: flex-end; gap: 12px 28px; }
h1 { font-size: 22px; margin: 0; letter-spacing: -.01em; }
h2 { font-size: 17px; margin: 0 0 6px; }
h3 { font-size: 14.5px; margin: 16px 0 6px; }
.subtitle { color: var(--muted); margin: 2px 0 0; font-size: 13.5px; }
.links a { color: var(--accent); font-size: 13.5px; margin-right: 14px; }
.filters { display: flex; flex-wrap: wrap; gap: 14px; margin-left: auto; align-items: flex-end; }
.field { display: flex; flex-direction: column; gap: 4px; font-size: 12.5px; font-weight: 600; color: var(--muted); }
select { font: inherit; color: var(--ink); background: var(--surface); border: 1px solid var(--line); border-radius: 8px; padding: 7px 10px; min-height: 38px; }
.card { background: var(--surface); border: 1px solid var(--line); border-radius: 12px; padding: 20px 22px; margin: 18px 0; }
.note { color: var(--muted); font-size: 13.5px; margin: 4px 0 10px; max-width: 110ch; }
.table-wrap { overflow-x: auto; border: 1px solid var(--line); border-radius: 8px; }
table { border-collapse: collapse; width: 100%; font-variant-numeric: tabular-nums; font-size: 13.5px; }
th { background: var(--head); color: var(--head-ink); text-align: left; font-weight: 600; padding: 9px 12px; white-space: nowrap; }
td { padding: 7px 12px; border-top: 1px solid var(--line); vertical-align: top; }
td.num, th.num { text-align: right; white-space: nowrap; }
tbody tr:nth-child(even) { background: var(--surface-2); }
tr.grp td { background: var(--lane); font-weight: 700; }
td.src { color: var(--muted); font-size: 12px; max-width: 70ch; }
.chip { display: inline-block; font-size: 11px; font-weight: 600; padding: 1px 7px; border-radius: 10px; border: 1px solid var(--line); color: var(--muted); white-space: nowrap; }
.chip.data { color: var(--pos); border-color: var(--pos); }
.chip.literature { color: var(--accent); border-color: var(--accent); }
.chip.assumption { color: var(--warn); border-color: var(--warn); }
.toc a { color: var(--accent); margin-right: 14px; font-size: 13.5px; }
.chart svg { width: 100%; height: auto; display: block; }
.chart text { fill: var(--muted); font-size: 11px; }
.legend { display: flex; flex-wrap: wrap; gap: 6px 16px; font-size: 12.5px; color: var(--muted); margin-top: 6px; }
.legend span.sw { display: inline-block; width: 18px; height: 3px; vertical-align: middle; margin-right: 6px; border-radius: 2px; }
.grid2 { display: grid; grid-template-columns: 1fr; gap: 18px; }
footer { color: var(--muted); font-size: 12.5px; margin-top: 18px; }
@media (max-width: 700px) { main, .top-inner { padding: 0 16px; } .card { padding: 16px; } }
"""


def esc(x):
    return _html.escape(str(x), quote=True)


def page(title, heading, subtitle, links, body, script=""):
    link_html = "".join(f'<a href="{esc(h)}">{esc(t)}</a>' for t, h in links)
    return f"""<!doctype html>
<html lang="no">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<style>{STYLE}</style>
</head>
<body>
<header class="top"><div class="top-inner">
  <div><h1>{esc(heading)}</h1><p class="subtitle">{subtitle}</p><p class="subtitle links">{link_html}</p></div>
  <div class="filters" id="filters"></div>
</div></header>
<main>
{body}
</main>
{script}
</body>
</html>
"""
