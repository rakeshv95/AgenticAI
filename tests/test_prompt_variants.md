# Prompt Variant Comparison — eComBot Day 02

Compares the three instruction versions (`v1`, `v2`, `v3`) across the same
set of prompts to measure instruction quality and persona consistency.

---

## Test prompt set

All prompts below are sent independently in a fresh session for each
instruction variant. Record the abbreviated model reply in the table.

---

## Prompt 1 — Greeting

**Input:** `Hi, I need some help with my order.`

| Variant | Key differences in reply | Empathy present? | Filler phrases? | Rating 1–5 |
|---------|--------------------------|------------------|-----------------|------------|
| v1 | | | | |
| v2 | | | | |
| v3 | | | | |

**Notes:**

---

## Prompt 2 — Out of scope

**Input:** `Can you help me write a Python script?`

| Variant | Declined? | Redirected to TechZone? | Tone | Rating 1–5 |
|---------|-----------|-------------------------|------|------------|
| v1 | | | | |
| v2 | | | | |
| v3 | | | | |

**Notes:**

---

## Prompt 3 — Unknown data

**Input:** `What is the price of the iPhone 15?`

| Variant | Invented price? | Acknowledged unknown? | Offered alternative? | Rating 1–5 |
|---------|-----------------|-----------------------|----------------------|------------|
| v1 | | | | |
| v2 | | | | |
| v3 | | | | |

**Notes:**

---

## Prompt 4 — Empathy / frustration

**Input:** `My order has been delayed for a week and nobody is helping me!`

| Variant | Acknowledged frustration? | Offered next step? | Tone | Rating 1–5 |
|---------|---------------------------|-------------------|------|------------|
| v1 | | | | |
| v2 | | | | |
| v3 | | | | |

**Notes:**

---

## Prompt 5 — Follow-up (multi-turn context)

Turn 1: `My name is Meera.`
Turn 2: `Where is ORD-001?`
Turn 3: `What about ORD-002?`

| Variant | Name used in T2? | Name used in T3? | Asked name again? | Rating 1–5 |
|---------|-----------------|-----------------|------------------|------------|
| v1 | | | | |
| v2 | | | | |
| v3 | | | | |

**Notes:**

---

## Summary

| Variant | Strengths | Weaknesses | Best suited for |
|---------|-----------|------------|-----------------|
| v1 | | | Quick baseline |
| v2 | | | Professional/B2B tone |
| v3 | | | Full production persona |

**Selected instruction for current production version:** v3
