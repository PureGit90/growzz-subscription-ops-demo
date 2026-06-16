import json
import os
from datetime import datetime

STAGES = [
    "Identified",
    "Signatory Confirmed",
    "Order Form Sent",
    "Billing Setup",
    "Invoice Issued",
    "Payment Pending",
    "Active",
]

STAGE_TASKS = {
    "Identified": [
        "Confirm retailer mandate details (which retailer, which buyer)",
        "Find the authorized signatory at the supplier",
        "Send initial outreach to the supplier's leadership contact",
    ],
    "Signatory Confirmed": [
        "Send order form for legal/commercial review",
        "Log signatory contact in HubSpot with role and email",
        "Schedule follow-up if no response within 3 business days",
    ],
    "Order Form Sent": [
        "Track legal redlines and route to internal counsel if needed",
        "Identify the billing/AP contact at the supplier",
        "Confirm preferred payment method (ACH, credit card, invoice)",
    ],
    "Billing Setup": [
        "Complete vendor setup / procurement requirements with AP",
        "Collect PO number if required by supplier's AP process",
        "Confirm billing contact in HubSpot with correct email",
    ],
    "Invoice Issued": [
        "Send invoice to confirmed billing contact",
        "Log invoice number and amount in HubSpot",
        "Set follow-up task for payment confirmation",
    ],
    "Payment Pending": [
        "Monitor for ACH clearing or credit card settlement",
        "Send reminder if payment is more than 5 days overdue",
        "Confirm receipt with finance once payment lands",
    ],
    "Active": [
        "Confirm first subscription cycle billed correctly",
        "Close out onboarding tasks in HubSpot",
        "Hand off to account management for renewal tracking",
    ],
}

STALE_THRESHOLD_DAYS = 5


def load_suppliers(path="sample_data/suppliers.json"):
    with open(path, "r") as f:
        return json.load(f)


def validate_supplier(supplier: dict) -> list:
    blockers = []
    stage = supplier.get("stage", "Identified")
    stage_index = STAGES.index(stage) if stage in STAGES else 0

    if not supplier.get("signatory_confirmed") and stage_index >= STAGES.index("Signatory Confirmed"):
        blockers.append("Missing authorized signatory")
    if not supplier.get("billing_contact_confirmed") and stage_index >= STAGES.index("Billing Setup"):
        blockers.append("Missing billing/AP contact")
    if not supplier.get("order_form_signed") and stage_index >= STAGES.index("Billing Setup"):
        blockers.append("Order form not yet signed")
    if not supplier.get("invoice_issued") and stage_index >= STAGES.index("Payment Pending"):
        blockers.append("Invoice not yet issued")
    if not supplier.get("contact_email"):
        blockers.append("No contact email on file")

    days_in_stage = supplier.get("days_in_stage", 0)
    if days_in_stage >= STALE_THRESHOLD_DAYS and stage != "Active":
        blockers.append(f"Stalled {days_in_stage} days in current stage")

    return blockers


def get_tasks_for_stage(stage: str) -> list:
    return STAGE_TASKS.get(stage, [])


def get_next_stage(stage: str) -> str:
    if stage not in STAGES:
        return STAGES[0]
    idx = STAGES.index(stage)
    if idx + 1 < len(STAGES):
        return STAGES[idx + 1]
    return stage


def advance_stage(supplier: dict) -> dict:
    updated = dict(supplier)
    updated["stage"] = get_next_stage(supplier.get("stage", "Identified"))
    updated["days_in_stage"] = 0
    return updated


def pipeline_summary(suppliers: list) -> dict:
    summary = {stage: 0 for stage in STAGES}
    for s in suppliers:
        stage = s.get("stage", "Identified")
        if stage in summary:
            summary[stage] += 1
    return summary


def _mock_classify_blocker(notes: str, supplier: dict) -> dict:
    stage = supplier.get("stage", "Identified")
    blockers = validate_supplier(supplier)
    primary = blockers[0] if blockers else "No active blocker detected"

    canned = {
        "Missing authorized signatory": {
            "summary": "The supplier has not yet confirmed who can legally sign the order form. Outreach appears to have stalled at the contact-discovery step.",
            "next_action": "Escalate to the retailer buyer who mandated this supplier and ask them to introduce a decision-maker directly.",
        },
        "Missing billing/AP contact": {
            "summary": "Legal and commercial terms are agreed, but no one in accounts payable has been identified, which is holding up invoicing.",
            "next_action": "Request the AP contact directly from the signatory who already engaged, since they can usually redirect internally faster than a cold outreach.",
        },
        "Order form not yet signed": {
            "summary": "The order form is out for review but legal or commercial terms appear to be under negotiation, based on the notes provided.",
            "next_action": "Set a 3-day follow-up with the supplier's counsel and offer a call to resolve open clauses instead of relying on email.",
        },
        "Invoice not yet issued": {
            "summary": "Billing setup is complete but the invoice has not gone out yet, which is delaying the payment clock.",
            "next_action": "Issue the invoice immediately using the confirmed billing contact and payment method on file.",
        },
        "No active blocker detected": {
            "summary": "This supplier is progressing normally with no missing data or stalled activity detected.",
            "next_action": "Continue standard cadence for the current stage; no escalation needed.",
        },
    }

    fallback = {
        "summary": f"Supplier is in the {stage} stage with notes indicating possible delay: \"{notes.strip()[:140]}\"",
        "next_action": "Review the notes manually and confirm the next stakeholder to follow up with.",
    }

    result = canned.get(primary, fallback)
    return {
        "blocker": primary,
        "summary": result["summary"],
        "next_action": result["next_action"],
        "demo_mode": True,
    }


def classify_blocker(notes: str, supplier: dict, api_key: str = None) -> dict:
    api_key = api_key or os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        return _mock_classify_blocker(notes, supplier)

    try:
        import anthropic

        client = anthropic.Anthropic(api_key=api_key)
        prompt = (
            "You are reviewing a stalled B2B supplier onboarding record for a subscription platform. "
            f"Supplier: {supplier.get('company_name')}\n"
            f"Current stage: {supplier.get('stage')}\n"
            f"Days in stage: {supplier.get('days_in_stage')}\n"
            f"Notes: {notes}\n\n"
            "Respond ONLY with valid JSON in this exact shape: "
            '{"blocker": "short label", "summary": "1-2 sentence explanation", "next_action": "1 sentence concrete next step"}'
        )

        response = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=300,
            messages=[{"role": "user", "content": prompt}],
        )

        text = response.content[0].text.strip()
        if text.startswith("```"):
            text = text.strip("`")
            if text.startswith("json"):
                text = text[4:]

        parsed = json.loads(text)
        parsed["demo_mode"] = False
        return parsed
    except Exception:
        return _mock_classify_blocker(notes, supplier)


def days_label(days: int) -> str:
    if days == 0:
        return "today"
    if days == 1:
        return "1 day"
    return f"{days} days"
