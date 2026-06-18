"""
Merge the activity-recency run into Test_FINAL.xlsx — intelligently:

- MATCH  (new top contact == existing): add the activity-based score + reason,
          KEEP the existing (ZeroBounce-validated) email.
- SWAP   (contact changed AND existing email is NOT ZB-validated): take the new
          activity-scored contact (its email is harvestapi-status, flagged).
- PROTECT(contact changed BUT existing email IS ZB-validated): keep the validated
          contact/email; note the more-recent alternative without dropping a good email.
- none / cap-hit: leave the row unchanged.

Activity results are from run_activity.py (captured 2026-06-18).
"""
import openpyxl

# Captured activity-run output (the full 4-signal scorecard).
ACTIVITY = {
    "1-800-Flowers.com": {"name": "Nicole Berry", "title": "Transportation Manager",
        "band": "Medium", "days": 4374, "email": None,
        "reason": 'Medium (4): photo ✓; last active 4374d ago (stale); 209 conn; role matches freight terms ("transportation")'},
    "Axalta": {"name": "Steve Pompizzi", "title": "International Logistics Manager, Americas",
        "band": "High", "days": 5, "email": None,
        "reason": 'High (8): photo ✓; active 5d ago; 968+ conn; role matches freight terms ("transportation, intermodal, logistics")'},
    "Bath and Body Works": {"name": "Alexander Haas", "title": "Sr. Manager, Logistics Operations",
        "band": "Medium", "days": 346, "email": None,
        "reason": 'Medium (5): photo ✓; last active 346d ago (stale); 617+ conn; role matches freight terms ("logistics")'},
    "Boscov's Department Store": {"name": "Jeff Steinfurth", "title": "Director of Transportation",
        "band": "Medium", "days": 4554, "email": "jeff.steinfurth@boscovs.com",
        "reason": 'Medium (5): photo ✓; last active 4554d ago (stale); 1300+ conn; role matches freight terms ("transportation, truckload, outbound")'},
    "Chefs' Warehouse, Inc.": {"name": "Dwight Haynes", "title": "Regional Transportation Manager",
        "band": "Medium", "days": 749, "email": "dwight.haynes@chefswarehouse.com",
        "reason": 'Medium (4): photo ✓; last active 749d ago (stale); 236 conn; role matches freight terms ("transportation")'},
    "Conagra Brands": {"name": "Jess Kosch", "title": "Transportation Manager",
        "band": "Medium", "days": 264, "email": None,
        "reason": 'Medium (5): photo ✓; last active 264d ago (stale); 541+ conn; role matches freight terms ("transportation")'},
    "Diamond Pet Foods": {"name": "Jeff Schwartz", "title": "Director of Logistics",
        "band": "Medium", "days": 3431, "email": None,
        "reason": 'Medium (5): photo ✓; last active 3431d ago (stale); 1145+ conn; role matches freight terms ("transportation, logistics")'},
    "James Hardie Building Products": {"name": "Brad Schliwa", "title": "Logistics Manager",
        "band": "Medium", "days": None, "email": None,
        "reason": 'Medium (3): no photo; activity unknown; 377 conn; role matches freight terms ("logistics")  ⚠ no profile photo'},
    # Lipton: genuine gap. Premium Waters: cap-hit (kept).
}

wb = openpyxl.load_workbook("Test_FINAL.xlsx")
ws = wb.active
H = [c.value for c in ws[1]]
idx = {h: i for i, h in enumerate(H)}


def cell(r, name):
    return ws.cell(row=r, column=idx[name] + 1)


def strip_score_notes(src):
    keep = [p.strip() for p in (src or "").split("||")
            if p.strip() and "Scorecard" not in p and "Contact:" not in p
            and "Contact score" not in p and "Activity-recency" not in p
            and "More-active" not in p]
    return keep


for r in range(2, ws.max_row + 1):
    company = cell(r, "Company").value
    a = ACTIVITY.get(company)
    if not a:
        continue
    existing_name = (cell(r, "Contact Name").value or "").strip()
    existing_src = cell(r, "Source / How Verified").value or ""
    zb_valid = "zerobounce=valid" in existing_src.lower()
    notes = strip_score_notes(existing_src)

    if a["name"] == existing_name:                                  # MATCH
        cell(r, "Confidence Level").value = a["band"]
        notes.append(f"Scorecard[4-signal]: {a['reason']}")
        action = "MATCH (activity added, email kept)"
    elif zb_valid:                                                  # PROTECT
        notes.append(f"More-active-candidate (not swapped to keep ZB-valid email): "
                     f"{a['name']}, {a['title']}, {a['band']}, "
                     f"{'active '+str(a['days'])+'d' if a['days'] is not None else 'activity unknown'}")
        action = "PROTECT (kept validated email)"
    else:                                                           # SWAP
        cell(r, "Contact Name").value = a["name"]
        cell(r, "Contact Title").value = a["title"]
        cell(r, "Contact E-Mail").value = a["email"] or ""
        cell(r, "Confidence Level").value = a["band"]
        notes.append(f"Scorecard[4-signal]: {a['reason']}")
        notes.append("Email: harvestapi-status only (ZeroBounce credits exhausted — re-validate when topped up)")
        action = "SWAP (activity contact, email unvalidated)"

    cell(r, "Source / How Verified").value = " || ".join(notes)
    print(f"{company:32} {action}")

wb.save("Test_FINAL.xlsx")
print("saved Test_FINAL.xlsx")
