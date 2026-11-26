"""Download Mattilsynet's active driftsplaner and write a readable Excel workbook.

Raw API responses are saved unchanged under data/mattilsynet/; the workbook next to
them is derived from that file. Source: Mattilsynet open API
(https://akvakultur-offentlig-api.fisk.mattilsynet.io/docs/), NLOD licence.
"""
from datetime import date
from pathlib import Path
import json
import urllib.request

import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parent
URL = "https://akvakultur-offentlig-api.fisk.mattilsynet.io/api/driftsplaner/v1/aktive/soknader"
CLIENT_ID = "nhh-master-thesis"
PAGE = 200


def fetch_all():
    """Every active plan from the open API, page by page."""
    plans, offset = [], 0
    while True:
        request = urllib.request.Request(f"{URL}?limit={PAGE}&offset={offset}",
                                         headers={"Client-Id": CLIENT_ID, "Accept": "application/json"})
        with urllib.request.urlopen(request, timeout=60) as response:
            page = json.load(response)
        plans += page
        if len(page) < PAGE:
            return plans
        offset += PAGE


def tables(plans):
    """The plans as tables: one row per plan, fallow period, stocking, move and technology."""
    rows = {k: [] for k in ("plans", "fallow", "stocking", "moves", "technology")}
    for p in plans:
        s = p["søknad"]
        site = dict(site_no=p["lokalitet"]["lokalitetsnummer"], site_name=p["lokalitet"]["navn"],
                    company=p["organisasjon"]["navn"])
        tech = s["teknologier"]
        rows["plans"].append(dict(
            **site, org_no=p["organisasjon"]["organisasjonsnummer"], plan_from_year=p["periodeStart"],
            submitted=s["rapporteringstidspunkt"][:10], in_operation="Yes" if s["harDrift"] else "No",
            cleaner_fish={True: "Yes", False: "No"}.get(s["harRensefisk"], ""),
            fallow_periods=len(s["brakkleggingsperioder"]), stockings=len(s["utsettAvSettefisk"]),
            moves_out=len(s["flyttinger"]), receipts_in=len(s["mottakAvFisk"]),
            construction=", ".join(sorted({t["konstruksjon"] or "" for t in tech})),
            submersible=", ".join(sorted({t["nedsenkbarhet"] or "" for t in tech}))))
        for f in s["brakkleggingsperioder"]:
            rows["fallow"].append(dict(**site, date_from=f["datoFra"], date_to=f["datoTil"]))
        for u in s["utsettAvSettefisk"]:
            rows["stocking"].append(dict(**site, date_from=u["datoFra"], date_to=u["datoTil"], species=u["art"],
                                         permits=", ".join(u.get("tillatelser") or [])))
        for m in s["flyttinger"]:
            rows["moves"].append(dict(**site, date_from=m["datoFra"], date_to=m["datoTil"], species=m["art"],
                                      to_site_no=(m.get("mottakerLokalitet") or {}).get("lokalitetsnummer"),
                                      to_site_name=(m.get("mottakerLokalitet") or {}).get("navn"),
                                      to_company=(m.get("mottakerOrganisasjon") or {}).get("navn")))
        for t in tech:
            rows["technology"].append(dict(**site, construction=t["konstruksjon"], wall_type=t["konstruksjonTetthet"],
                                           water_intake_depth=t["vanninntakDybde"],
                                           intake_disinfected=t["erVanninntakDesinfisert"],
                                           submersible=t["nedsenkbarhet"]))
    frames = {k: pd.DataFrame(v) for k, v in rows.items()}
    for k in ("fallow", "stocking", "moves"):
        if not frames[k].empty:
            for c in ("date_from", "date_to"):
                frames[k][c] = pd.to_datetime(frames[k][c])
    frames["plans"] = frames["plans"].sort_values(["in_operation", "site_name"], ascending=[False, True])
    return frames


HEADERS = {
    "plans": ["Site no.", "Site name", "Company", "Org. no.", "Plan from year", "Submitted", "In operation",
              "Cleaner fish", "Fallow periods", "Stockings", "Moves out", "Fish received", "Construction", "Submersible"],
    "fallow": ["Site no.", "Site name", "Company", "From", "To"],
    "stocking": ["Site no.", "Site name", "Company", "From", "To", "Species", "Permits"],
    "moves": ["Site no.", "Site name", "Company", "From", "To", "Species", "To site no.", "To site name", "To company"],
    "technology": ["Site no.", "Site name", "Company", "Construction", "Wall type", "Water intake depth",
                   "Intake disinfected", "Submersible"],
}
SHEETS = {"plans": "Plans", "fallow": "Fallow periods", "stocking": "Stocking",
          "moves": "Moves", "technology": "Technology"}


def write_workbook(frames, path, retrieved, raw_name):
    """The tables as sheets of one Excel workbook, with a read-me sheet first."""
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        pd.DataFrame().to_excel(writer, sheet_name="Read me", index=False)
        for key, sheet in SHEETS.items():
            frame = frames[key].copy()
            frame.columns = HEADERS[key]
            frame.to_excel(writer, sheet_name=sheet, index=False)
    wb = load_workbook(path)
    head_fill, bold = PatternFill("solid", fgColor="E8EFF5"), Font(name="Arial", bold=True)
    for key, sheet in SHEETS.items():
        ws = wb[sheet]
        for row in ws.iter_rows():
            for cell in row:
                cell.font = bold if cell.row == 1 else Font(name="Arial")
                if cell.row == 1:
                    cell.fill = head_fill
                    cell.alignment = Alignment(wrap_text=True, vertical="center")
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        for i, header in enumerate(HEADERS[key], start=1):
            values = [len(str(c.value)) for c in ws[get_column_letter(i)][1:] if c.value is not None]
            ws.column_dimensions[get_column_letter(i)].width = min(45, max(len(header), *values, 8) + 2)
            if header in ("From", "To"):
                for c in ws[get_column_letter(i)][1:]:
                    c.number_format = "yyyy-mm-dd"
        if key == "fallow" and ws.max_row > 1:
            ws["F1"] = "Weeks"; ws["F1"].font = bold; ws["F1"].fill = head_fill
            for r in range(2, ws.max_row + 1):
                ws[f"F{r}"] = f"=ROUND((E{r}-D{r}+1)/7,1)"
                ws[f"F{r}"].font = Font(name="Arial")
            ws.column_dimensions["F"].width = 9
            ws.auto_filter.ref = ws.dimensions
    ws = wb["Read me"]
    lines = [
        ("Mattilsynet driftsplaner (operation plans) for sea sites", True),
        (f"Retrieved {retrieved} from Mattilsynet's open API (NLOD licence): "
         "https://akvakultur-offentlig-api.fisk.mattilsynet.io/docs/ — endpoint /api/driftsplaner/v1/aktive/soknader", False),
        (f"Raw API response kept unchanged in data/mattilsynet/{raw_name}. Rebuild: python fetch_mattilsynet_driftsplaner.py", False),
        ("", False),
        ("What the sheets contain", True),
        ("Plans: one row per site plan. 'In operation' = the company plans production at the site; many plans are empty.", False),
        ("Fallow periods: planned fallowing (brakklegging), with length in weeks.", False),
        ("Stocking: planned smolt stocking windows (utsett av settefisk). Number of fish and smolt weight are NOT published.", False),
        ("Moves: planned transfers of fish to another site (flytting).", False),
        ("Technology: cage type per site. Construction ÅPEN = open, LUKKET = closed; Submersible NEDSENKBAR = can be submerged.", False),
        ("", False),
        ("Limits", True),
        ("Only active plans from Mattilsynet's new system (first plans for 2027–2028). No historical plans. Dates are planned, not realised.", False),
        ("Species are FAO codes, e.g. SAL = Atlantic salmon, TRR = rainbow trout.", False),
    ]
    for i, (text, is_head) in enumerate(lines, start=1):
        ws[f"A{i}"] = text
        ws[f"A{i}"].font = Font(name="Arial", bold=is_head, size=12 if i == 1 else 10)
    ws.column_dimensions["A"].width = 130
    wb.move_sheet("Read me", offset=-wb.index(wb["Read me"]))
    wb.save(path)


def main():
    retrieved = date.today().isoformat()
    plans = fetch_all()
    raw_dir = ROOT / "data/mattilsynet"
    raw_dir.mkdir(parents=True, exist_ok=True)
    raw_name = f"driftsplaner_aktive_{retrieved}.json"
    (raw_dir / raw_name).write_text(json.dumps(plans, ensure_ascii=False, indent=1), encoding="utf-8")
    path = raw_dir / f"driftsplaner_{retrieved}.xlsx"
    frames = tables(plans)
    write_workbook(frames, path, retrieved, raw_name)
    print(f"{len(plans)} plans; {frames['plans'].in_operation.eq('Yes').sum()} in operation")
    print(f"Raw: {raw_dir / raw_name}\nWorkbook: {path}")


if __name__ == "__main__":
    main()
