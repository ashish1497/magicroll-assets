"""Rights receipt: one row per visual cleared for use, exportable as CSV and JSON."""
import csv
import io
import json

from .rights import is_cleared

COLUMNS = ["visual", "category", "label", "license_or_permission", "proof_link", "credit_line",
           "approver", "timestamp", "source_link"]
LABEL_TXT = {"green": "Free to use", "blue": "Free with credit", "yellow": "Needs review (approved)"}


def receipt_rows(result) -> list:
    rows = []
    for c in result.final:
        if not is_cleared(c):
            continue
        dec = getattr(c, "permission", None) or {}
        st = dec.get("status")
        if st == "granted":
            lic = f"Permission from {dec.get('credit_name') or 'creator'} on {dec.get('platform', '')}".strip()
            proof = dec.get("proof") or c.landing_url
        else:
            lic = c.license_raw or "unknown"
            proof = c.license_url or c.landing_url
            if st == "approved" and dec.get("note"):
                lic += f" (editor note: {dec['note']})"
        rows.append({
            "visual": (c.description or c.title)[:120],
            "category": c.category,
            "label": LABEL_TXT.get(c.label, c.label),
            "license_or_permission": lic,
            "proof_link": proof,
            "credit_line": c.credit_line,
            "approver": dec.get("editor") or "auto (license rule)",
            "timestamp": dec.get("at") or (result.started_at or "")[:16],
            "source_link": c.landing_url,
        })
    return rows


def to_csv(rows: list) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLUMNS)
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def to_json(rows: list, result) -> str:
    inc = result.incident
    return json.dumps({
        "story": inc.summary_en, "language": inc.language, "incident_date": inc.incident_date,
        "run_started_at": result.started_at,
        "disclaimer": "Rights labels are indicative, not legal advice. A human editor reviews every visual before publishing.",
        "visuals": rows,
    }, ensure_ascii=False, indent=2)
