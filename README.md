# Supplier Onboarding Ops Console

Demo for Growzz, a B2B SaaS platform for consumer goods and grocery retail. Streamlit app that simulates the enterprise subscription onboarding workflow: a retailer mandates a supplier to join Growzz, and the supplier moves through signatory confirmation, order form, billing setup, invoicing, and payment until active.

## What It Does

1. A new supplier record is captured (company, mandating retailer, contact, deal size, contract type)
2. The pipeline engine validates the record and flags missing pieces automatically — no signatory, no billing contact, stalled order form — instead of someone manually chasing each one
3. Suppliers advance through stages: Identified → Signatory Confirmed → Order Form Sent → Billing Setup → Invoice Issued → Payment Pending → Active
4. Each stage generates a task checklist mirroring what would live in HubSpot tasks
5. Claude API reads free-text notes on a stalled supplier and returns a blocker classification plus a suggested next action
6. A dashboard shows every supplier in the pipeline with stage, blocker count, and days-in-stage for daily triage

## How to Run

```bash
# Install dependencies
pip install -r requirements.txt

# Set your Anthropic API key (optional — app runs in sample mode without it)
export ANTHROPIC_API_KEY=sk-ant-...

# Run the app
streamlit run app.py
```

Open [http://localhost:8501](http://localhost:8501) in your browser.

## Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `ANTHROPIC_API_KEY` | No | Anthropic API key for live blocker analysis. Without it, the app returns realistic sample analysis. |

You can also set this in `.streamlit/secrets.toml`:
```toml
ANTHROPIC_API_KEY = "sk-ant-..."
```

## Project Structure

```
.
├── app.py                     # Streamlit app (main entry point)
├── onboarding_engine.py       # validation, stage logic, AI blocker classification
├── requirements.txt           # Python dependencies
├── workflow.md                # Mermaid architecture diagram
├── sample_data/
│   └── suppliers.json         # 6 sample supplier records across all stages
└── README.md
```

## Model

Uses `claude-haiku-4-5-20251001` for blocker classification — fast and cheap for short, structured reads of stalled-supplier notes. In production, this runs against live HubSpot deal notes instead of the local sample file.

## Production Architecture

```
HubSpot deal created (retailer mandate) → validation + stage automation
  → Claude API blocker analysis on stalled deals → HubSpot tasks auto-created
  → Ops dashboard for daily triage
```

The Streamlit demo simulates the same validation and blocker-classification logic without HubSpot access, using a local sample dataset of 6 suppliers. No CRM records are read or written in the demo.
