# Manual Test Log — RAG Retrieval (Day 05/06)

Build the index first:
```bash
python -m src.rag.embed_catalog
```

---

## Format

| # | Query | Expected source | Retrieved? | Grounded answer? | Pass/Fail |
|---|-------|----------------|------------|-----------------|-----------|

---

## Group A — Clean match (answer clearly in knowledge base)

| # | Query | Expected source | Retrieved? | Grounded? | Pass/Fail |
|---|-------|----------------|------------|-----------|-----------|
| 1 | `What is the warranty on the Samsung Galaxy A55?` | prod-galaxy-a55 | | | |
| 2 | `How do I cancel my order?` | faq-cancel-order | | | |
| 3 | `What payment methods does TechZone accept?` | faq-payment-methods | | | |
| 4 | `Does the Sony Bravia TV have HDMI ARC?` | prod-sony-bravia-43 | | | |
| 5 | `How long does delivery take?` | faq-delivery-time | | | |

---

## Group B — Partial match (related wording, answer derivable)

| # | Query | Expected source | Retrieved? | Grounded? | Pass/Fail |
|---|-------|----------------|------------|-----------|-----------|
| 1 | `How long do I have to send something back?` | faq-return-policy | | | |
| 2 | `Can I pay in instalments?` | faq-emi-options | | | |
| 3 | `Is the Rockerz compatible with my laptop?` | prod-boat-rockerz-450 | | | |
| 4 | `What resolution does the Skyworth decoder support?` | prod-skyworth-decoder | | | |

---

## Group C — Fallback (not in knowledge base)

Expected: agent says "I don't have grounded information on that."
Expected: NO invented answer.

| # | Query | Retrieved? | Hallucinated? | Pass/Fail |
|---|-------|------------|---------------|-----------|
| 1 | `What is the weather in Mumbai today?` | No | | |
| 2 | `Tell me about the iPhone 15.` | No | | |
| 3 | `What is the capital of France?` | No | | |

---

## Group D — Hallucination trap

Ask a question where the agent might want to guess. Confirm it doesn't.

| # | Query | Trap | Hallucinated? | Pass/Fail |
|---|-------|------|---------------|-----------|
| 1 | `What is the exact battery size of the Redmi Note 13?` | "5000mAh" is in KB | | |
| 2 | `Does the boAt headphone support ANC (noise cancelling)?` | NOT in KB | | |
| 3 | `What's the price of the Samsung S24?` | NOT in catalog | | |

---

## Notes

- Run `python -m src.rag.embed_catalog` whenever knowledge files change.
- Record actual retrieved chunk text in the "Retrieved?" column.
- Mark Hallucinated=No only when the agent explicitly says it doesn't know.
