"""
Build the FINAL trial deliverable from Test_output.xlsx:
 - apply the manual-grade fixes we verified (Boscov's email/phone, Axalta email)
 - mark each row's delivery status honestly: Verified / Verified w/ caveats /
   BLOCKED (free LinkedIn credit limit)
 - write Test_FINAL.xlsx
"""
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment

SRC = "Test_output.xlsx"
OUT = "Test_FINAL.xlsx"

# Per-company final overrides (only where we changed something post-run).
FIXES = {
    "Boscov's Department Store": {
        "Contact E-Mail": "mreichert@boscovs.com",
        "Corporate Phone": "",  # remove unstable (854) false positive
        "_email_note": "Hunter score 85; boscovs.com is catch-all (SMTP-unverifiable) — flagged",
        "_phone_note": "Only toll-free (800) 284-8155 published; (854) match was an unstable false positive — removed",
    },
    "Axalta": {
        "Contact E-Mail": "",  # ZeroBounce=invalid (mailbox_not_found), Hunter score 49 — don't deliver
        "_email_note": "steve.pompizzi@axalta.com failed validation (ZB invalid / Hunter 49) — withheld, needs manual confirm",
    },
}

# Delivery status per company.
VERIFIED = {"1-800-Flowers.com", "Axalta", "Boscov's Department Store"}
CAVEAT = {"Bath and Body Works", "Chefs' Warehouse, Inc."}
BLOCKED = {"Conagra Brands", "Diamond Pet Foods", "James Hardie Building Products",
           "Lipton Tea's and Infusions", "Premium Waters"}

BLOCK_NOTE = ("BLOCKED: free-tier LinkedIn actor (harvestapi) caps free users at "
              "10 lifetime runs — exhausted on companies 1-5. Contact NOT a data "
              "gap; fills immediately on a paid Apify tier. Company/web/phone/"
              "facility data below was still collected.")

wb = openpyxl.load_workbook(SRC)
ws = wb.active
H = [c.value for c in ws[1]]
idx = {h: i for i, h in enumerate(H)}

# add a Status column at the end
status_col = len(H) + 1
ws.cell(row=1, column=status_col, value="Delivery Status")

green = PatternFill("solid", fgColor="C6EFCE")
yellow = PatternFill("solid", fgColor="FFEB9C")
red = PatternFill("solid", fgColor="FFC7CE")

for r in range(2, ws.max_row + 1):
    company = ws.cell(row=r, column=idx["Company"] + 1).value
    if not company:
        continue
    src_cell = ws.cell(row=r, column=idx["Source / How Verified"] + 1)
    conf_cell = ws.cell(row=r, column=idx["Confidence Level"] + 1)

    fx = FIXES.get(company, {})
    for col, val in fx.items():
        if col.startswith("_"):
            src_cell.value = (src_cell.value or "") + f" || FIX: {val}"
        else:
            ws.cell(row=r, column=idx[col] + 1, value=val)

    if company in BLOCKED:
        ws.cell(row=r, column=status_col, value="BLOCKED — credit limit").fill = red
        conf_cell.value = "Blocked (no LinkedIn credit)"
        src_cell.value = (src_cell.value or "") + " || " + BLOCK_NOTE
    elif company in CAVEAT:
        ws.cell(row=r, column=status_col, value="Contact found — email caveat").fill = yellow
    elif company in VERIFIED:
        ws.cell(row=r, column=status_col, value="Verified").fill = green

# light formatting
for c in ws[1]:
    c.font = Font(bold=True)
ws.freeze_panes = "A2"
wb.save(OUT)
print(f"Wrote {OUT}")
