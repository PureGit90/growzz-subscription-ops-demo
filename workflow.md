# Workflow

```mermaid
graph LR
    A[Trigger: Retailer mandates supplier to join Growzz] --> B[Input: Supplier record captured]
    B --> C[Process: Validate record + advance pipeline stage]
    C --> D[Process: AI blocker analysis on stalled suppliers]
    D --> E[Output: HubSpot record updated - company, contact, stage, tasks]
    E --> F[Verify: Dashboard shows stage, blockers, days-in-stage]
    F -->|Blocker resolved| C
    F -->|No blockers| G[Active: Subscription billing live]
```

## Production Architecture

```
Retailer mandate (email/HubSpot deal) → Supplier record created in HubSpot
  → Validation engine flags missing signatory/billing contact
  → Stage automation moves deal through pipeline (Identified → Active)
  → Claude API reads stalled-supplier notes and suggests next action
  → HubSpot tasks auto-created per stage
  → Ops dashboard surfaces blockers and days-in-stage for daily triage
```

The Streamlit demo simulates the same validation, stage-advancement, and AI blocker-classification logic outside of HubSpot, using a local sample dataset instead of live CRM records.
