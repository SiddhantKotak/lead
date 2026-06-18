"""
Run contact discovery WITH activity recency (the full 4-signal scorecard) on all
10 companies. Display-only — does not overwrite Test_FINAL. Resilient to free-tier
run-cap exhaustion (a company that returns nothing is just flagged).
"""
import openpyxl
from dotenv import load_dotenv
load_dotenv(override=True)
from pipeline.enrich import discover_contacts

wb = openpyxl.load_workbook("Test_FINAL.xlsx")
ws = wb.active
H = [c.value for c in ws[1]]
idx = {h: i for i, h in enumerate(H)}

companies = []
for r in ws.iter_rows(min_row=2, values_only=True):
    d = dict(zip(H, r))
    companies.append(d["Company"])

for company in companies:
    try:
        dc = discover_contacts(company, max_items=6, with_activity=True)
    except Exception as e:
        print(f"{company:32} ERROR {type(e).__name__}", flush=True)
        continue
    if not dc["scored"]:
        print(f"{company:32} -> (none: {dc['flag']})", flush=True)
        continue
    top = dc["scored"][0]
    em = dc["emails"].get(top.contact.name, {})
    print(f"{company:32} -> {top.contact.name} | {top.band}({top.score}) "
          f"| days_active={top.contact.days_since_activity} "
          f"| {top.contact.title[:30]}", flush=True)
    print(f"    reason: {top.reason}", flush=True)
    print(f"    email: {em.get('email')} (harvestapi status={em.get('status')})", flush=True)
