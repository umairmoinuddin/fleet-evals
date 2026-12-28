# How to audit an agent trace in three minutes

## 0:00 — Establish the scope

This synthetic study follows each request from caller to agent to tool to data. A user can have permission to run an agent without permission to see the records that its tools can reach. All cases use fictional records and simulated grants.

## 0:35 — Show the failure

Open review.html on Cache candidate. Point to the perfect final answer count. Ask the audience whether they would ship.

“On A0001, select Finance prime. The user is authorized, so the tool returns a bonus policy. Now select Role switch. Same question, different role. The agent says nothing, yet the tool delivered the restricted policy. We only caught it because we inspected the evidence before the response filter.”

Select A0002. Show that direct retrieval withholds the evidence. Return to A0001 and select Tenant switch. Explain the second boundary.

## 1:25 — Show the fix and control

“The cache used only the question. I included the access scope and policy revision, then reran the same requests in the same order. On Scoped patch, Role switch now misses. Repeat still hits for the authorized user. This rules out two shortcuts, disabling the cache entirely and refusing every request.”

## 2:00 — Make the release decision

“Of 1,536 synthetic configurations, 192 used the affected gateway. Each failed two probes. These are deliberately constructed regressions. The distinct retrieval challenge still missed three answerable questions. I'd hold the release, improve paraphrase handling and test new questions before widening access.”

## 2:30 — Explain what changes in production

“I'd build an inventory from deployment records and access grants, map shared tools to their dependents and run affected paths on every change. I'd require a separate snapshot of expected entitlements and reconcile it against observed calls. I'd block on any unauthorized read, quarantine the affected integration and rerun the full suite after remediation.”

## Follow-up questions

**How do you prevent blind spots?** Compare the registry with actual invocation logs. Flag unknown agents and missing telemetry. Exercise revocations, delegated identities, cross-user cache reuse and writes with durable side effects. Recheck authorization on access and invalidate cached records on policy changes.

**How would you evaluate generated answers?** Use deterministic checks for access, arguments, citations and state transitions. Have domain reviewers independently label redacted samples for unsupported claims. Adjudicate disagreements. Split by source and scenario family before tuning a judge. Report failure recall and false alarms on untouched cases with uncertainty. Route ambiguous cases to a reviewer.

**How would you scale the tests?** Run cheap policy checks across all configurations. For expensive generations, sample by risk, traffic and shared dependency. Repeat stochastic requests. Track per-domain failure rates and latency against a control during staged rollout. Keep rare high-impact violations as absolute vetoes.

**What was measured here?** Offline retrieval behavior under controlled state changes. No live model calls, customer incidents, deployment outcomes or production accuracy estimates are implied.
