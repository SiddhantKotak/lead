"""
Orchestrator: company list in -> scored & enriched sheet out.

Runs the no-key stages live (resolve, description, corporate phone, facilities)
and the key-gated stages (LinkedIn scorecard, email) when keys are present —
otherwise those cells are FLAGGED, never guessed. Matches Test.xlsx columns.

Usage:
    python -m pipeline.run Test.xlsx Test_output.xlsx
"""
from __future__ import annotations

import os
import sys
import openpyxl

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

from .resolve import resolve
from .company_info import get_description
from .phones import scrape_corporate_phone
from .facilities.engine import get_facilities
from .enrich import discover_contacts, validate_email_zerobounce, find_email_hunter

# ZeroBounce credit budget for the whole run (only ~5 on the free key).
ZB_BUDGET = {"left": int(os.getenv("ZEROBOUNCE_BUDGET", "5"))}

TARGET_TITLES = [
    "Transportation Manager", "Director of Transportation", "Logistics Manager",
    "Director of Logistics", "Traffic Manager", "Senior Transportation Manager",
    "Senior Logistics Manager", "Logistics Sourcing Manager",
    "Logistics Procurement Manager", "Transportation Procurement Manager",
    "Transportation Sourcing Manager",
]

OUT_HEADERS = [
    "Company", "Company Description", "Company Website", "Corporate Phone",
    "Facility Locations (City, ST, type)", "Contact Name", "Contact Title",
    "Contact E-Mail", "Contact Direct Dial", "Contact Cell",
    "Source / How Verified", "Confidence Level",
]


def read_companies(path: str) -> list[str]:
    wb = openpyxl.load_workbook(path)
    ws = wb.active
    names = []
    for row in ws.iter_rows(min_row=2, values_only=True):
        for cell in row:
            if cell and str(cell).strip():
                names.append(str(cell).strip())
                break
    return names


def fmt_facilities(facs) -> str:
    return " | ".join(f"{f.city}, {f.state} ({f.type})" for f in facs)


def process(company: str) -> dict:
    row = {h: "" for h in OUT_HEADERS}
    sources, flags = [], []
    row["Company"] = company

    # 1. website (verified)
    r = resolve(company)
    if r.verified:
        row["Company Website"] = r.website
        sources.append("Website: verified live (name match on page)")
    else:
        flags.append(f"Website: {r.flag}")
        row["Confidence Level"] = "Low"
        row["Source / How Verified"] = "; ".join(flags)
        return row
    base = r.website

    # 2. description
    d = get_description(base)
    if d["description"]:
        row["Company Description"] = d["description"]
        sources.append("Description: company site meta/about")
    elif d["flag"]:
        flags.append(f"Description: {d['flag']}")

    # 3. corporate phone (local only)
    p = scrape_corporate_phone(base)
    if p["phone"]:
        row["Corporate Phone"] = p["phone"]
        sources.append(f"Phone: scraped {p['source'].split('//')[-1]} (toll-free excluded)")
    if p["flag"]:
        flags.append(f"Phone: {p['flag']}")

    # 4. facilities (tiered union: SEC 10-K + job-mining, then locations fallback)
    fr = get_facilities(company, base)
    if fr.facilities:
        row["Facility Locations (City, ST, type)"] = " | ".join(
            f"{x.city}, {x.state} ({x.type})" for x in fr.facilities)
        sources.append("Facilities: " + "; ".join(
            f"{x.city} {x.state} [{'+'.join(x.sources)}, {x.confidence}]"
            for x in fr.facilities))
    for fl in fr.flags:
        flags.append(f"Facilities: {fl}")

    # 5. contacts + scorecard (LinkedIn via harvestapi)
    dc = discover_contacts(company)
    if dc["scored"]:
        top = dc["scored"][0]
        row["Contact Name"] = top.contact.name
        row["Contact Title"] = top.contact.title
        row["Confidence Level"] = top.band
        sources.append(f"Contact: LinkedIn search + scorecard -> {top.reason}")
        sources.append("Activity-recency signal: not collected (needs posts scrape) — scored as unknown")

        # LinkedIn gives no phone — these columns are honestly blank
        flags.append("Direct dial / cell: not available from LinkedIn — needs phone-append source")

        # 6. email: prefer harvestapi's, fallback Hunter, validate via ZeroBounce (budgeted)
        em = dc["emails"].get(top.contact.name, {})
        email = em.get("email")
        email_src = em.get("source")
        if not email:
            domain = base.split("//")[-1].replace("www.", "")
            hf = find_email_hunter(top.contact.name, domain)
            email, email_src = hf.get("email"), "hunter"
            if not email and hf.get("flag"):
                flags.append(f"Email: {hf['flag']}")
        if email:
            note = f"Email: {email_src}"
            if em.get("status"):
                note += f" (status={em['status']}, catch_all={em.get('catch_all')})"
            if ZB_BUDGET["left"] > 0:
                v = validate_email_zerobounce(email)
                ZB_BUDGET["left"] -= 1
                note += f" | ZeroBounce={v['result']}"
                if v.get("flag"):
                    flags.append(f"Email validation: {v['flag']}")
            else:
                note += " | ZeroBounce skipped (out of credits)"
            row["Contact E-Mail"] = email
            sources.append(note)
    elif dc["flag"]:
        flags.append(f"Contacts: {dc['flag']}")
        if not row["Confidence Level"]:
            row["Confidence Level"] = "No matching contact"

    row["Source / How Verified"] = " || ".join(sources + [f"FLAG: {x}" for x in flags])
    return row


def main(in_path: str, out_path: str):
    companies = read_companies(in_path)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Leads"
    ws.append(OUT_HEADERS)
    for i, company in enumerate(companies, 1):
        print(f"[{i}/{len(companies)}] {company}", flush=True)
        try:
            row = process(company)
        except Exception as e:
            row = {h: "" for h in OUT_HEADERS}
            row["Company"] = company
            row["Source / How Verified"] = f"FLAG: pipeline error: {e}"
            row["Confidence Level"] = "Error"
        ws.append([row[h] for h in OUT_HEADERS])
        wb.save(out_path)  # save incrementally so partial runs are recoverable
    print(f"Saved -> {out_path}")


if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else "Test.xlsx"
    dst = sys.argv[2] if len(sys.argv) > 2 else "Test_output.xlsx"
    main(src, dst)
