# ROI Benchmarking Companion Guide

This repository focuses on **Execution Integrity**—stress-testing whether an agent respects state versioning, approval gates, standing rules, retry idempotency, and low-confidence ASR boundaries.

This guide adds the companion lens: **Decision Integrity & Commercial ROI**. It helps you use outputs from `report.json` to judge whether a multi-agent harness actually outperforms simpler alternatives.

---

## 1. The Level 0–3 Baseline Ladder

Always benchmark your agent against the simplest option that could solve the task:

| Level | Architecture | Best For |
| :--- | :--- | :--- |
| **Level 0** | Deterministic code, rules, SQL/API workflows | Fixed logic, zero ambiguity, high volume |
| **Level 1** | Single LLM call + structured JSON output + deterministic wrapper | Extraction, classification, drafting |
| **Level 2** | Single reasoning agent + MCP/tools + Policy Shield | Moderate ambiguity, bounded tool calls |
| **Level 3** | Multi-agent execution harness (orchestrator + specialists + HITL) | High ambiguity, cross-system coordination, high blast radius |

**Rule of thumb:** Move up a level only when the extra coordination creates measurable business lift that exceeds the added cost, latency, and risk.

---

## 2. The Net Value per Task Equation

```text
Net Value per Task = (ΔSuccess Lift × Business Value)
                   - (C_tokens/latency + C_HITL review + E[Error/Incident Loss])
