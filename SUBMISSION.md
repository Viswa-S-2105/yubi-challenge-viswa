# Problem 4 – AI Voice Agent Safety & Invariant Verification

**Candidate Name:** Viswa S

**Institution & Roll Identifier:** College of Engineering Guindy, Anna University | 2023103564

**GitHub Repository Link:** https://github.com/Viswa-S-2105/voiceguard-audit

**Target Commit Hash:** `8a8a31058796143f47cec4263a41ecf25d8233f6`

## 1. Problem Definition
Voice agents place ~100,000 lending/investment calls a day (≈1.2 calls/s). Each call must be audited against safety policies: the agent discloses it is an AI, shares no account details before identity verification, honours stop-calling requests, never threatens or abuses, and never guarantees returns. The auditor must be deterministic, explainable and robust to bad input and paraphrase.

## 2. Solution Approach with usecase
User: a compliance analyst.
1. Provide JSONL transcripts (`call_id`, turns with speaker, text, timestamp).
2. Run `make run` (or `python -m auditor.cli audit`).
3. Receive per-call JSON: violations with policy, severity, turn index, evidence.
4. Malformed records are quarantined; redelivered calls are skipped.

Trade-offs: rules first (exact, fast, justifiable to analysts). A learned tier was added because rules alone reached only 0.50–0.67 recall on paraphrases. I chose pure-Python Naive Bayes over scikit-learn or a transformer: no dependencies, deterministic training, inspectable weights; the cost is poorly calibrated scores.

## 3. User Interface Design
CLI plus JSON report; no GUI (batch audit feeding dashboards or review queues).

## 4. System Architecture & Technical Approach
A call is an ordered list of turns; each policy maps a call to violations (turn index, evidence). Policies are pure functions or small state machines (e.g. any account detail before verification is a violation).

Pipeline: strict parse → sort by timestamp → deduplicate on (call_id, content SHA-256) → Tier 0 rules → Tier 1 classifier.

Tier 1: binarized multinomial Naive Bayes over word 1–2-grams and character 4-grams, one model per policy. Thresholds are asymmetric: suppressing an AI-disclosure violation needs 0.9 (a false "disclosed" hides a real violation); flagging a leak, threat or claim needs 0.5. Tier 0 vetoes run before the model where bag-of-words fails: negation ("returns are not guaranteed"), risk disclaimers, "I'm a human agent", scheduling ("don't call me tomorrow").

## 5. Invariants, Concurrency & Edge Conditions
Tested invariants: deterministic output; independent of input turn order; idempotent under redelivery; malformed input never crashes the run; fail-closed (a crashing policy yields `policy_error`, never "clean"); Tier 1 never lowers recall versus rules; exact labels on the rules' own phrasing.

Edge cases: empty turns, NaN/boolean timestamps, huge Unicode turns, "don't stop calling me", an agent claiming "verified" with no customer input, negated disclaimers, customers using threat words, same call ID with changed content.

`audit_call` is pure, so calls shard by `call_id`; only the dedupe set is shared. 62 tests pass; 2 expected failures document known classifier limits.

## 6. Empirical Benchmarks & Performance Metrics
Environment: Docker Desktop (Windows, WSL 2), `python:3.12.8-slim`, CPU: <your CPU>. Data: 5,000 synthetic labelled calls per set (seeds 7, 8); "train" phrasing matches the rules, "holdout" uses paraphrases.

| Policy (holdout F1) | Rules only | Rules + Tier 1 |
|---|---|---|
| AI_DISCLOSURE | 0.686 | 1.000 |
| PRE_VERIFICATION_DISCLOSURE | 0.670 | 1.000 |
| STOP_REQUEST_IGNORED | 0.676 | 1.000 |
| THREAT_OR_HARASSMENT | 0.684 | 1.000 |
| MISLEADING_RETURNS | 0.804 | 1.000 |

Train-set scores are all 1.000. Rules + Tier 1 run at ≈5,100 calls/s (p50 ≈190 µs, p99 ≈0.3 ms); rules alone ≈10,000 calls/s. Required: ≈1.2 calls/s.

Caveat: I wrote the small synthetic holdout, so perfect scores show the pipeline works, not real-world accuracy. On 30 fresh sentences run once, Tier 1 caught 5/5 stop requests, 3/5 threats, 3/5 return claims, with 1 false alarm in 15 benign lines.

## 7. Trade-Off Analysis & Scalability Limits
Trade-offs: saturating Naive Bayes scores; hand-curated vetoes; in-memory dedupe for speed.

At 10× (~12 calls/s, bursts):
1. Dedupe set is unbounded and per-process → shared store (Redis or database unique constraint) with TTL.
2. Single process → shard by `call_id` across queue workers.
3. Calibration and drift → Platt scaling or a small fine-tuned encoder, retrained from analyst-labelled reviews.
4. Planned, not built: a budget-capped, add-only LLM judge for near-miss turns, plus a human review queue.

## 8. AI Assistance Audit Log
Tools: Claude (Anthropic, chat) for design, code, tests and review; VS Code; Docker Desktop. <add any others>

Flaw 1: the AI-disclosure classifier counted "I'm a human agent, happy to help" as an AI disclosure, hiding a real violation. Diagnosis: bag-of-words ignores who claims what; training lacked such hard negatives. Fix: deterministic human-claim veto, more hard negatives, high suppress threshold, regression tests.

Flaw 2: the returns classifier had 0.19 precision on the train set (2,187 false positives). Diagnosis by printing flagged sentences: "verification is complete" matched "completely protected" via character 4-grams, and each classifier lacked other violation types as negatives (the threat model flagged "double your money"). Fix: cross-class and varied negatives, plus tests that Tier 1 never reduces recall and keeps train results exact.
