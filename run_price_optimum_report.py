"""Optimal rule by salmon price, per strategy and site-cycle (no simulation here):

    python run_price_optimum_report.py     -> outputs/economics/price_optimum_report.html

Reads outputs/optimisation/<site>/cycle_<N>/grid.csv (run_optimisation.py) and prices every
admissible rule at every price on the price grid with the same EAV formula as the economic
report. One-technology strategies: EAV by harvest weight, one line per price, optimum marked.
Two-phase strategies: heatmap over transfer and harvest weight at a chosen price, with the
optimum cell at every price outlined and labelled with its price range.
"""
from datetime import datetime
from pathlib import Path
import csv
import json
import math
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from economics.pages import page

RUNS = ROOT / "outputs/optimisation"
OUT = ROOT / "outputs/economics/price_optimum_report.html"
SINGLE = [("conventional_matched", "Åpen merd"), ("submerged", "Nedsenkbar merd"), ("semi_closed", "Semi-lukket")]
STAGED = [("semi_closed_to_open", "Semi-lukket → åpen"), ("semi_closed_to_submerged", "Semi-lukket → nedsenkbar")]
load = lambda p: json.loads((ROOT / p).read_text(encoding="utf-8-sig"))


def eav(row, price, r):
    if row["admissible"] != "True":
        return None
    npv = price * float(row["pv_gutted_kg"]) - float(row["pv_cost_nok"])
    years = float(row["cycle_weeks"]) / 52
    return round((npv / years if r == 0 else npv * r / (1 - (1 + r) ** -years)) / 1e6, 3)


def main():
    opt = load("config/optimisation.json")
    sites = load("config/sites.json")
    r = load("config/economics/shared.json")["discount_rate_real_annual"]["value"]
    prices = opt["price_grid_nok_per_kg_gutted"]
    runs = []
    for site, cycle in opt["runs"]:
        path = RUNS / site / f"cycle_{cycle}" / "grid.csv"
        if not path.exists():
            print(f"Skipped {site} cycle {cycle}: no grid.csv")
            continue
        rows = list(csv.DictReader(path.open(encoding="utf-8")))
        run = dict(key=f"{site}_{cycle}", name=sites[site]["name"], cycle=cycle, single={}, staged={})
        for sid, _ in SINGLE:
            g = sorted((x for x in rows if x["strategy"] == sid), key=lambda x: float(x["harvest_kg"]))
            run["single"][sid] = dict(h=[float(x["harvest_kg"]) for x in g],
                                      eav={str(p): [eav(x, p, r) for x in g] for p in prices})
        for sid, _ in STAGED:
            g = [x for x in rows if x["strategy"] == sid]
            ts = sorted({float(x["transfer_g"]) for x in g})
            hs = sorted({float(x["harvest_kg"]) for x in g})
            cell = {(float(x["transfer_g"]), float(x["harvest_kg"])): x for x in g}
            run["staged"][sid] = dict(t=ts, h=hs, eav={str(p): [[eav(cell[(t, h)], p, r) if (t, h) in cell else None for t in ts] for h in hs]
                                                       for p in prices})
        runs.append(run)
    if not runs:
        sys.exit("No optimisation results; run run_optimisation.py first")
    data = dict(runs=runs, prices=prices, default_price=opt["default_price_nok_per_kg_gutted"],
                single=SINGLE, staged=STAGED, r=r, reference=opt["reference_rule"])
    body = """
<section class="card">
  <h2>Hvordan sidene leses</h2>
  <p class="note">For hver strategi viser siden hvilken regel som gir høyest EAV (årlig ekvivalent verdi, mill. kr per år) ved hver laksepris, og hvor mye EAV-en endrer seg med regelen. <b>Én teknologi</b> (åpen, nedsenkbar, semi-lukket): én linje per pris over slaktevekten, med optimum markert med sirkel. <b>To faser</b>: varmekart over overføringsvekt og slaktevekt ved valgt pris (velg over). Ruten med tykk ramme er optimum ved valgt pris; tynne rammer er optimum ved andre priser, med prisene skrevet i ruten. Grå ruter: regelen slakter ikke innen datagrunnlaget eller bryter kapasiteten. Under hver graf står optimum for alle prisene.</p>
</section>
<div id="single"></div>
<div id="staged"></div>
<footer id="generated"></footer>
"""
    script = "<script>\nconst D = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + ";\n" + JS + "\n</script>"
    html = page("Optimum etter pris", "Optimal regel etter laksepris",
                f"Kombo uten lisens og fast FCR · alle beløp i faste 2024-kroner, {round(100 * r, 1):g} % realrente".replace(".", ","),
                [("Økonomisk rapport →", "economic_report.html"), ("Parametere og kostnader →", "parameter_report.html")],
                body, script)
    html = html.replace('<div class="filters" id="filters"></div>',
                        '<div class="filters"><label class="field">Lokalitet og syklus <select id="run"></select></label>'
                        '<label class="field">Pris i varmekartene (kr/kg sløyd) <select id="hprice"></select></label></div>')
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(html, encoding="utf-8")
    print(f"Report: {OUT} ({OUT.stat().st_size / 1e6:.1f} MB)")


JS = r"""
const nb = (v, d = 0) => v == null || !isFinite(v) ? "–" : v.toLocaleString("nb-NO", { minimumFractionDigits: d, maximumFractionDigits: d });
const wlab = g => g >= 1000 ? `${nb(g / 1000, 1)} kg` : `${nb(g)} g`;
const store = { get: k => { try { return localStorage.getItem(k); } catch (e) { return null; } }, set: (k, v) => { try { localStorage.setItem(k, v); } catch (e) {} } };
let run = D.runs[0], hp = D.default_price;
const LINE_PRICES = D.prices.filter(p => p % 10 === 0);
// Light to dark: low price light, high price dark (blue ramp).
const priceColor = p => { const a = (p - D.prices[0]) / (D.prices.at(-1) - D.prices[0]); return `hsl(212, ${45 + 30 * a}%, ${72 - 46 * a}%)`; };
const svg = (w, h, inner) => `<svg viewBox="0 0 ${w} ${h}" role="img">${inner}</svg>`;

function argmax(arr) { let b = -1, v = -Infinity; arr.forEach((x, i) => { if (x != null && x > v) { v = x; b = i; } }); return b; }
function ticks(lo, hi, n = 6) { const raw = (hi - lo) / n, m = Math.pow(10, Math.floor(Math.log10(raw))), s = [1, 2, 2.5, 5, 10].map(f => f * m).find(f => f >= raw); const out = []; for (let v = Math.ceil(lo / s) * s; v <= hi + 1e-9; v += s) out.push(+v.toFixed(6)); return out; }

function singleChart(sid, label) {
  const S = run.single[sid], hs = S.h;
  const all = LINE_PRICES.flatMap(p => S.eav[p]).filter(v => v != null);
  if (!all.length) return `<section class="card"><h2>${label}</h2><p class="note">Ingen regel slakter innen datagrunnlaget.</p></section>`;
  const W = 1000, H = 420, L = 64, R = 70, T = 16, B = 44, lo = Math.min(...all), hi = Math.max(...all), pad = (hi - lo) * 0.06 || 1;
  const X = h => L + (h - hs[0]) / (hs.at(-1) - hs[0] || 1) * (W - L - R), Y = v => T + (hi + pad - v) / (hi - lo + 2 * pad) * (H - T - B);
  let g = "";
  for (const v of ticks(lo - pad, hi + pad)) g += `<line x1="${L}" x2="${W - R}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--grid)"/><text x="${L - 8}" y="${Y(v) + 4}" text-anchor="end">${nb(v, Math.abs(hi - lo) < 5 ? 1 : 0)}</text>`;
  if (lo < 0 && hi > 0) g += `<line x1="${L}" x2="${W - R}" y1="${Y(0)}" y2="${Y(0)}" stroke="var(--muted)" stroke-dasharray="4 3"/>`;
  for (const h of hs) g += `<text x="${X(h)}" y="${H - B + 18}" text-anchor="middle">${nb(h, 2)}</text>`;
  g += `<text x="${(L + W - R) / 2}" y="${H - 6}" text-anchor="middle">Slaktevekt (kg)</text><text transform="translate(14 ${(T + H - B) / 2}) rotate(-90)" text-anchor="middle">EAV (mill. kr/år)</text>`;
  for (const p of LINE_PRICES) {
    const ys = S.eav[p], c = priceColor(p);
    let d = "", pen = false;
    ys.forEach((v, i) => { if (v == null) { pen = false; return; } d += `${pen ? "L" : "M"}${X(hs[i]).toFixed(1)},${Y(v).toFixed(1)}`; pen = true; });
    g += `<path d="${d}" fill="none" stroke="${c}" stroke-width="2.2"/>`;
    const b = argmax(ys);
    if (b >= 0) g += `<circle cx="${X(hs[b])}" cy="${Y(ys[b])}" r="6" fill="${c}" stroke="var(--opt)" stroke-width="1.5"><title>${p} kr/kg: optimum ${nb(hs[b], 2)} kg, EAV ${nb(ys[b], 1)} mill. kr/år</title></circle>`;
    const last = ys.map((v, i) => [v, i]).filter(([v]) => v != null).at(-1);
    if (last) g += `<text x="${X(hs[last[1]]) + 8}" y="${Y(last[0]) + 4}" style="fill:${c};font-weight:600">${p} kr</text>`;
  }
  const rows = D.prices.map(p => { const ys = S.eav[p], b = argmax(ys); return b < 0 ? `<tr><td>${p} kr</td><td colspan="3">ingen regel slakter</td></tr>`
      : `<tr><td>${p} kr</td><td class="num">${nb(hs[b], 2)} kg</td><td class="num">${nb(ys[b], 1)}</td><td class="num">${nb(ys[b] - (ys[hs.indexOf(D.reference.harvest_weight_kg)] ?? NaN), 1)}</td></tr>`; }).join("");
  return `<section class="card"><h2>${label}</h2><p class="note">Én linje per pris (hver 10. krone), sirkel = optimum ved den prisen. Tabellen viser optimum ved alle prisene.</p>
    <div class="chart">${svg(W, H, g)}</div>
    <div class="table-wrap" style="margin-top:12px"><table><thead><tr><th>Laksepris (kr/kg sløyd)</th><th class="num">Optimal slaktevekt</th><th class="num">EAV ved optimum (mill. kr/år)</th><th class="num">Gevinst mot fast regel (${nb(D.reference.harvest_weight_kg, 1)} kg)</th></tr></thead><tbody>${rows}</tbody></table></div></section>`;
}

function ranges(list) {
  const s = list.slice().sort((a, b) => a - b), out = []; let a = s[0], prev = s[0];
  for (const p of s.slice(1).concat([null])) { if (p !== null && p - prev === D.prices[1] - D.prices[0]) { prev = p; continue; } out.push(a === prev ? `${a}` : `${a}–${prev}`); a = prev = p; }
  return out.join(", ");
}

function heatmap(sid, label) {
  const S = run.staged[sid], ts = S.t, hs = S.h, M = S.eav[hp];
  const vals = M.flat().filter(v => v != null);
  if (!vals.length) return `<section class="card"><h2>${label}</h2><p class="note">Ingen regel slakter innen datagrunnlaget.</p></section>`;
  const opt = {}; // "i,j" -> prices with the optimum there
  const optAt = {};
  for (const p of D.prices) { let best = null, v = -Infinity; S.eav[p].forEach((row, i) => row.forEach((x, j) => { if (x != null && x > v) { v = x; best = [i, j]; } })); if (best) { (opt[best.join(",")] ||= []).push(p); optAt[p] = { i: best[0], j: best[1], v }; } }
  const cw = 52, ch = 34, L = 70, T = 10, W = L + cw * ts.length + 20, H = T + ch * hs.length + 50, lo = Math.min(...vals), hi = Math.max(...vals);
  const col = v => { const a = hi > lo ? (v - lo) / (hi - lo) : 1; return `hsl(212, ${30 + 45 * a}%, ${92 - 60 * a}%)`; };
  let g = "";
  hs.forEach((_, ii) => { const i = hs.length - 1 - ii, h = hs[i], y = T + ii * ch; /* highest harvest weight on top */ g += `<text x="${L - 8}" y="${y + ch / 2 + 4}" text-anchor="end">${nb(h, 2)} kg</text>`;
    ts.forEach((t, j) => { const v = M[i][j], x = L + j * cw;
      g += `<rect x="${x}" y="${y}" width="${cw - 2}" height="${ch - 2}" rx="3" fill="${v == null ? "var(--lane)" : col(v)}"><title>Overføring ${wlab(t)}, slakt ${nb(h, 2)} kg: ${v == null ? "slakter ikke innen datagrunnlaget" : `EAV ${nb(v, 1)} mill. kr/år ved ${hp} kr`}</title></rect>`;
      const ps = opt[`${i},${j}`];
      if (ps) { const here = ps.includes(hp);
        g += `<rect x="${x + 1}" y="${y + 1}" width="${cw - 4}" height="${ch - 4}" rx="3" fill="none" stroke="var(--opt)" stroke-width="${here ? 3.2 : 1.4}"/>`;
        g += `<text x="${x + cw / 2 - 1}" y="${y + ch / 2 + 4}" text-anchor="middle" style="fill:${v != null && col(v) && (v - lo) / (hi - lo || 1) > .55 ? "#fff" : "#111"};font-size:10px;font-weight:700">${ranges(ps)}</text>`; } }); });
  ts.forEach((t, j) => g += `<text x="${L + j * cw + cw / 2 - 1}" y="${T + hs.length * ch + 16}" text-anchor="middle">${wlab(t)}</text>`);
  g += `<text x="${L + cw * ts.length / 2}" y="${H - 6}" text-anchor="middle">Overføringsvekt fra semi-lukket (fase 1 → fase 2)</text>`;
  const rows = D.prices.map(p => { const o = optAt[p]; return o ? `<tr${p === hp ? ' style="font-weight:700"' : ""}><td>${p} kr</td><td class="num">${wlab(ts[o.j])}</td><td class="num">${nb(hs[o.i], 2)} kg</td><td class="num">${nb(o.v, 1)}</td></tr>` : `<tr><td>${p} kr</td><td colspan="3">ingen regel slakter</td></tr>`; }).join("");
  return `<section class="card"><h2>${label}</h2><p class="note">Fargen er EAV ved ${hp} kr/kg (lys = lav, mørk = høy, ${nb(lo, 1)} til ${nb(hi, 1)} mill. kr/år). Tykk ramme = optimum ved ${hp} kr. Tynn ramme = optimum ved prisene som står i ruten (kr/kg).</p>
    <div class="chart" style="overflow-x:auto"><div style="min-width:${W}px">${svg(W, H, g)}</div></div>
    <div class="table-wrap" style="margin-top:12px"><table><thead><tr><th>Laksepris (kr/kg sløyd)</th><th class="num">Optimal overføringsvekt</th><th class="num">Optimal slaktevekt</th><th class="num">EAV ved optimum (mill. kr/år)</th></tr></thead><tbody>${rows}</tbody></table></div></section>`;
}

function render() {
  document.getElementById("single").innerHTML = D.single.map(([sid, label]) => singleChart(sid, label)).join("");
  document.getElementById("staged").innerHTML = D.staged.map(([sid, label]) => heatmap(sid, label)).join("");
}
const runSel = document.getElementById("run"), priceSel = document.getElementById("hprice");
runSel.innerHTML = D.runs.map(r => `<option value="${r.key}">${r.name} · syklus ${r.cycle}</option>`).join("");
priceSel.innerHTML = D.prices.map(p => `<option value="${p}">${p} kr/kg</option>`).join("");
const sr = store.get("po-run"), sp = +store.get("po-price");
if (sr && D.runs.some(r => r.key === sr)) { runSel.value = sr; run = D.runs.find(r => r.key === sr); }
if (D.prices.includes(sp)) hp = sp;
priceSel.value = String(hp);
runSel.addEventListener("change", () => { run = D.runs.find(r => r.key === runSel.value); store.set("po-run", run.key); render(); });
priceSel.addEventListener("change", () => { hp = +priceSel.value; store.set("po-price", hp); render(); });
document.getElementById("generated").textContent = `Laget av run_price_optimum_report.py fra outputs/optimisation (${D.runs.length} sykluser).`;
render();
"""

if __name__ == "__main__":
    main()
