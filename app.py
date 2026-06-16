import os

import pandas as pd
import streamlit as st

from onboarding_engine import (
    STAGES,
    advance_stage,
    classify_blocker,
    get_tasks_for_stage,
    load_suppliers,
    pipeline_summary,
    validate_supplier,
)

st.set_page_config(page_title="Supplier Onboarding Ops Console", layout="wide")

if "suppliers" not in st.session_state:
    st.session_state.suppliers = load_suppliers()

if "selected_id" not in st.session_state:
    st.session_state.selected_id = st.session_state.suppliers[0]["id"]


def get_supplier(supplier_id):
    for s in st.session_state.suppliers:
        if s["id"] == supplier_id:
            return s
    return None


def update_supplier(updated):
    for i, s in enumerate(st.session_state.suppliers):
        if s["id"] == updated["id"]:
            st.session_state.suppliers[i] = updated
            return


st.title("Supplier Onboarding Ops Console")
st.caption("Simulates the Growzz enterprise subscription operations workflow: retailer mandate to active billing, run end to end through HubSpot-equivalent stages.")

with st.sidebar:
    st.header("Add a New Supplier")
    with st.form("new_supplier_form"):
        company_name = st.text_input("Company name")
        retailer = st.text_input("Retailer that mandated them")
        contact_name = st.text_input("Contact name")
        contact_email = st.text_input("Contact email")
        deal_size = st.number_input("Deal size ($)", min_value=0, value=50000, step=5000)
        contract_type = st.selectbox("Contract type", ["ACH", "Credit Card", "Invoice"])
        submitted = st.form_submit_button("Add Supplier")

        if submitted and company_name:
            new_id = f"SUP-{1000 + len(st.session_state.suppliers) + 1}"
            new_supplier = {
                "id": new_id,
                "company_name": company_name,
                "retailer": retailer or "Unspecified",
                "contact_name": contact_name or "",
                "contact_email": contact_email or "",
                "deal_size": deal_size,
                "contract_type": contract_type,
                "stage": "Identified",
                "days_in_stage": 0,
                "signatory_confirmed": False,
                "billing_contact_confirmed": False,
                "order_form_signed": False,
                "invoice_issued": False,
                "payment_received": False,
                "notes": "",
            }
            st.session_state.suppliers.append(new_supplier)
            st.session_state.selected_id = new_id
            st.success(f"Added {company_name} to the pipeline.")

    st.divider()
    if st.button("Load Sample Supplier"):
        sample = {
            "id": f"SUP-{1000 + len(st.session_state.suppliers) + 1}",
            "company_name": "Cascade Ridge Foods",
            "retailer": "Kroger",
            "contact_name": "Alyssa Monroe",
            "contact_email": "alyssa.monroe@cascaderidgefoods.com",
            "deal_size": 73000,
            "contract_type": "ACH",
            "stage": "Identified",
            "days_in_stage": 2,
            "signatory_confirmed": False,
            "billing_contact_confirmed": False,
            "order_form_signed": False,
            "invoice_issued": False,
            "payment_received": False,
            "notes": "Retailer mandate received yesterday, no contact made yet.",
        }
        st.session_state.suppliers.append(sample)
        st.session_state.selected_id = sample["id"]
        st.rerun()

    api_key_present = bool(os.environ.get("ANTHROPIC_API_KEY"))
    st.divider()
    st.caption("AI blocker analysis: " + ("live API connected" if api_key_present else "running in sample mode"))

st.subheader("Pipeline Overview")

summary = pipeline_summary(st.session_state.suppliers)
cols = st.columns(len(STAGES))
for col, stage in zip(cols, STAGES):
    col.metric(stage, summary[stage])

rows = []
for s in st.session_state.suppliers:
    blockers = validate_supplier(s)
    rows.append({
        "ID": s["id"],
        "Company": s["company_name"],
        "Retailer": s["retailer"],
        "Stage": s["stage"],
        "Deal Size": f"${s['deal_size']:,}",
        "Days in Stage": s["days_in_stage"],
        "Blockers": len(blockers),
        "Blocker Detail": "; ".join(blockers) if blockers else "None",
    })

df = pd.DataFrame(rows)
st.dataframe(df, use_container_width=True, hide_index=True)

st.divider()
st.subheader("Supplier Detail")

options = {f"{s['company_name']} ({s['id']})": s["id"] for s in st.session_state.suppliers}
selected_label = st.selectbox("Select a supplier", list(options.keys()))
selected_id = options[selected_label]
st.session_state.selected_id = selected_id

supplier = get_supplier(selected_id)

left, right = st.columns([1, 1])

with left:
    st.markdown(f"### {supplier['company_name']}")
    st.write(f"**Retailer mandate:** {supplier['retailer']}")
    st.write(f"**Contact:** {supplier['contact_name']} ({supplier['contact_email'] or 'no email on file'})")
    st.write(f"**Deal size:** ${supplier['deal_size']:,}")
    st.write(f"**Contract type:** {supplier['contract_type']}")
    st.write(f"**Current stage:** {supplier['stage']}")
    st.write(f"**Days in stage:** {supplier['days_in_stage']}")

    blockers = validate_supplier(supplier)
    if blockers:
        st.warning("Blockers detected:\n" + "\n".join(f"- {b}" for b in blockers))
    else:
        st.success("No blockers detected. Ready to advance.")

    if supplier["stage"] != "Active":
        if st.button("Advance to Next Stage", key=f"advance_{supplier['id']}"):
            updated = advance_stage(supplier)
            update_supplier(updated)
            st.rerun()

    st.markdown("#### Task Checklist")
    for task in get_tasks_for_stage(supplier["stage"]):
        st.checkbox(task, key=f"task_{supplier['id']}_{task[:20]}")

with right:
    st.markdown("#### AI Blocker Analysis")
    notes_input = st.text_area("Notes about this supplier", value=supplier.get("notes", ""), height=120, key=f"notes_{supplier['id']}")

    if st.button("Analyze Blocker", key=f"analyze_{supplier['id']}"):
        with st.spinner("Analyzing..."):
            result = classify_blocker(notes_input, supplier)
        st.session_state[f"analysis_{supplier['id']}"] = result

    analysis = st.session_state.get(f"analysis_{supplier['id']}")
    if analysis:
        st.markdown(f"**Blocker:** {analysis.get('blocker', 'Unknown')}")
        st.write(analysis.get("summary", ""))
        st.markdown(f"**Suggested next action:** {analysis.get('next_action', '')}")
        if analysis.get("demo_mode"):
            st.caption("Sample output — connect your API key for live results.")

st.divider()
st.caption("Demo simulates HubSpot-based supplier onboarding operations: company/contact records, pipeline stages, tasks, subscriptions, and invoices, mirrored outside the CRM for evaluation purposes.")
