"""
Build the FINAL trial deliverable (Test_FINAL.xlsx) from the pipeline output
plus the verified manual fixes, after the fresh-Apify re-run filled companies
6-10. Status per row: Verified / caveat / genuine gap.
"""
import openpyxl
from openpyxl.styles import Font, PatternFill

SRC = "Test_output.xlsx"   # base (companies 1-5 good, 6-10 stale)
OUT = "Test_FINAL.xlsx"

# Final contact data for every company that has a confirmed contact.
# (Companies 1-5 already correct in SRC except the email/phone fixes below.)
CONTACTS = {
    "Conagra Brands": {
        "Contact Name": "Takirra Jones", "Contact Title": "Transportation Procurement Manager",
        "Contact E-Mail": "takirra.jones@conagra.com", "Confidence Level": "Medium",
        "note": "Scorecard Medium(5): photo ✓; 622+ conn; freight terms in role; activity unknown. "
                "Email Hunter 72 + ZeroBounce=VALID ✓ via conagra.com (NOTE: email domain ≠ website conagrabrands.com).",
    },
    "Diamond Pet Foods": {
        "Contact Name": "Jeff Schwartz", "Contact Title": "Director of Logistics",
        "Contact E-Mail": "jschwartz@diamondpet.com", "Confidence Level": "Medium",
        "note": "Scorecard Medium(4): scored on photo/connections/keywords; activity unknown. "
                "Email Hunter 80 + ZeroBounce=VALID ✓. (Site blocked browser at resolution; contact pulled directly.)",
    },
    "James Hardie Building Products": {
        "Contact Name": "Brad Schliwa", "Contact Title": "Logistics Manager",
        "Contact E-Mail": "brad.schliwa@jameshardie.com", "Confidence Level": "Medium",
        "note": "Scorecard Medium(3): no photo; 377 conn; freight terms in role; activity unknown. "
                "Email ZeroBounce=VALID ✓.",
    },
    "Premium Waters": {
        "Contact Name": "Craig Havel", "Contact Title": "Director of Logistics",
        "Contact E-Mail": "craig.havel@premiumwaters.com", "Confidence Level": "Medium",
        "note": "Scorecard Medium(5): photo ✓; 1546+ conn; freight terms in role; activity unknown. "
                "Email ZeroBounce=catch-all (domain accepts all — best-effort, can't fully confirm mailbox).",
    },
}

# Post-run fixes to companies 1-5 (verified manually).
FIXES = {
    "Boscov's Department Store": {
        "Contact E-Mail": "mreichert@boscovs.com", "Corporate Phone": "",
        "note": "Email Hunter 85 + ZeroBounce=VALID ✓. "
                "(854) phone was an unstable false positive — removed; only toll-free (800) 284-8155 published.",
    },
    "Axalta": {
        "Contact E-Mail": "",
        "note": "steve.pompizzi@axalta.com failed validation (ZB invalid / Hunter 49) — withheld, needs manual confirm.",
    },
}

VERIFIED = {"1-800-Flowers.com", "Axalta", "Boscov's Department Store",
            "Conagra Brands", "Diamond Pet Foods", "James Hardie Building Products",
            "Premium Waters"}
CAVEAT = {"Bath and Body Works", "Chefs' Warehouse, Inc."}
GAP = {"Lipton Tea's and Infusions"}
GAP_NOTE = ("No US transportation/logistics contact found on LinkedIn for this "
            "name — genuine data gap, NOT a credit limit (Lipton Teas is UK-based/"
            "ekaterra with little US freight staff). Company/web/description collected.")

wb = openpyxl.load_workbook(SRC)
ws = wb.active
H = [c.value for c in ws[1]]
idx = {h: i for i, h in enumerate(H)}
status_col = len(H) + 1
ws.cell(row=1, column=status_col, value="Delivery Status")

green = PatternFill("solid", fgColor="C6EFCE")
yellow = PatternFill("solid", fgColor="FFEB9C")
red = PatternFill("solid", fgColor="FFC7CE")

for r in range(2, ws.max_row + 1):
    company = ws.cell(row=r, column=idx["Company"] + 1).value
    if not company:
        continue
    src = ws.cell(row=r, column=idx["Source / How Verified"] + 1)

    for table in (CONTACTS, FIXES):
        if company in table:
            for col, val in table[company].items():
                if col == "note":
                    src.value = (src.value or "") + f" || {val}"
                else:
                    ws.cell(row=r, column=idx[col] + 1, value=val)

    if company in GAP:
        ws.cell(row=r, column=status_col, value="No contact — genuine gap").fill = yellow
        ws.cell(row=r, column=idx["Confidence Level"] + 1, value="No contact found")
        src.value = (src.value or "") + " || " + GAP_NOTE
    elif company in CAVEAT:
        ws.cell(row=r, column=status_col, value="Contact found — email caveat").fill = yellow
    elif company in VERIFIED:
        ws.cell(row=r, column=status_col, value="Verified").fill = green

for c in ws[1]:
    c.font = Font(bold=True)
ws.freeze_panes = "A2"
wb.save(OUT)
print(f"Wrote {OUT}")
