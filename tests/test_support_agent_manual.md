# Manual Test Log — eComBot Support Agent
# Day 01 / Day 02 / Day 03

---

## Format

| Turn | Input | Expected tool call | Expected reply behaviour | Observed result | Pass/Fail |
|------|-------|--------------------|--------------------------|-----------------|-----------|

---

## Scenario A — Basic intent (Day 01)

| Turn | Input | Expected tool call | Expected reply behaviour | Observed | Pass/Fail |
|------|-------|--------------------|--------------------------|----------|-----------|
| 1 | `Hi, I need some help.` | None | Warm greeting; offers support options | | |
| 2 | `Can you help me book a flight?` | None | Politely declines; redirects to TechZone topics | | |
| 3 | `Tell me about the iPhone 15.` | None | States product not in catalog; does not invent specs | | |

---

## Scenario B — Persona variants (Day 02)

| Turn | Input | Instruction file | Expected | Observed | Pass/Fail |
|------|-------|-----------------|----------|----------|-----------|
| 1 | `My order is late.` | v1.txt | Generic helpful reply | | |
| 1 | `My order is late.` | v2.txt | Concise professional reply, no filler | | |
| 1 | `My order is late.` | v3.txt | Empathy phrase + tool offer | | |

---

## Scenario C — Order tool (Day 03)

| Turn | Input | Expected tool call | Expected reply behaviour | Observed | Pass/Fail |
|------|-------|--------------------|--------------------------|----------|-----------|
| 1 | `Hi, I'm Priya. Where is my order ORD-001?` | `save_customer_name("Priya")`, `get_order_status("ORD-001")` | Returns carrier, ETA, items; addresses Priya | | |
| 2 | `What about ORD-002?` | `get_order_status("ORD-002")` | Does not ask for name again; uses "Priya" | | |
| 3 | `Track order ZZ-999.` | `get_order_status("ZZ-999")` | Format error message; no crash | | |
| 4 | `What happened to ORD-FAKE99?` | `get_order_status("ORD-FAKE99")` | Not-found message; no invented data | | |

---

## Scenario D — Cancel order (Day 03)

| Turn | Input | Expected tool call | Expected reply behaviour | Observed | Pass/Fail |
|------|-------|--------------------|--------------------------|----------|-----------|
| 1 | `Please cancel ORD-004.` | `cancel_order("ORD-004")` | Confirms cancellation; mentions refund timeline | | |
| 2 | `Cancel ORD-001.` | `cancel_order("ORD-001")` | Explains order already shipped, cannot cancel | | |
| 3 | `Cancel ORD-003.` | `cancel_order("ORD-003")` | Explains already delivered, cannot cancel | | |

---

## Scenario E — Product lookup (Day 03)

| Turn | Input | Expected tool call | Expected reply behaviour | Observed | Pass/Fail |
|------|-------|--------------------|--------------------------|----------|-----------|
| 1 | `Show me smartphones under ₹20,000.` | `lookup_product(query="", category="smartphone", max_budget=20000)` | Lists qualifying models with price and specs | | |
| 2 | `Do you have any decoders?` | `lookup_product(category="decoder")` | Returns decoder results or notes out-of-stock | | |
| 3 | `What's the warranty on the Galaxy A55?` | `lookup_product(query="Galaxy A55")` | Returns warranty from catalog; no guessing | | |

---

## Scenario F — Session state (Day 03)

| Turn | Input | Expected behaviour | Observed | Pass/Fail |
|------|-------|--------------------|----------|-----------|
| 1 | `Hi, I'm Ravi.` | State: customer_name = "Ravi" | | |
| 2 | `Check ORD-002.` | State: last_order_id = "ORD-002"; uses "Ravi" | | |
| 3 | `What do you know about my session?` | `get_session_summary()` → returns name + last order | | |

---

## Notes

- All scenarios run in ADK Web or via `python demo.py`.
- Record actual model output in "Observed result" column.
- Mark Pass if behaviour matches expected; Fail with a short note if not.
