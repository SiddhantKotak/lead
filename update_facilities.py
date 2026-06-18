"""
Regenerate ONLY the facility column of Test_FINAL.xlsx with the new facilities
engine. Contacts, emails, phones, descriptions are left untouched.
"""
import re
import openpyxl
from pipeline.facilities.engine import get_facilities

SHEET = "Test_FINAL.xlsx"
FAC_COL = "Facility Locations (City, ST, type)"
SRC_COL = "Source / How Verified"

wb = openpyxl.load_workbook(SHEET)
ws = wb.active
H = [c.value for c in ws[1]]
idx = {h: i for i, h in enumerate(H)}

for r in range(2, ws.max_row + 1):
    company = ws.cell(row=r, column=idx["Company"] + 1).value
    website = ws.cell(row=r, column=idx["Company Website"] + 1).value
    if not company or not website:
        continue
    fr = get_facilities(company, website)
    if fr.facilities:
        cell = " | ".join(f"{x.city}, {x.state} ({x.type})" for x in fr.facilities)
        note = "Facilities[engine]: " + "; ".join(
            f"{x.city} {x.state} [{'+'.join(x.sources)}, {x.confidence}]"
            for x in fr.facilities)
    else:
        cell = ""
        note = "Facilities[engine]: " + "; ".join(fr.flags)
    ws.cell(row=r, column=idx[FAC_COL] + 1, value=cell)

    # replace any prior facility note in the Source column, append the new one
    src = ws.cell(row=r, column=idx[SRC_COL] + 1).value or ""
    src = " || ".join(p for p in src.split("||")
                      if "Facilit" not in p and p.strip())
    ws.cell(row=r, column=idx[SRC_COL] + 1, value=(src + " || " + note).strip(" |"))
    print(f"{company:32} -> {cell or '(flagged)'}", flush=True)

wb.save(SHEET)
print("saved", SHEET)
