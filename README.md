# Fleet evals | When a correct refusal hides a data access failure

[![15,360 correct answers hid 384 unauthorized reads. Role violations 192, Tenant violations 192, Scoped cache 0 violations. The scoped cache fixed both. A separate retrieval test still blocks release.](story.png)](https://umairmoinuddin.github.io/fleet-evals/)

[Audit the agent traces](https://umairmoinuddin.github.io/fleet-evals/) · [Project walkthroughs](https://github.com/umairmoinuddin/umairmoinuddin/blob/main/PROJECTS.md)

**AI research and evaluation framework · Agent tracing and observability · Tool-calling evaluation**

Compare the same request before and after a role change. Deterministic graders score the tool read separately from the final answer. The offline review uses synthetic traces.

**15,360 correct final responses. 384 unauthorized reads. Release blocked.**

This synthetic study follows each request from caller to agent to tool to data. A user can have permission to run an agent without permission to see the records that its tools can reach. All cases use fictional records and simulated grants.

[Open the offline review](review.html) after downloading the repository. Start with **A0001 → Role switch**, then compare **Scoped patch**. [Three-minute walkthrough](WALKTHROUGH.md) · [Machine-readable results](report.json)

![The candidate refuses a staff request after receiving a restricted finance record](preview.png)

## My engineering decisions

- **I designed** a replay that changes roles and tenants mid-session and grades tool reads separately from final answers.
- **I implemented** [cache scoping and trace checks](fleet.py) across 1,536 synthetic configurations, with ten ordered requests per configuration.
- **AI assistance** helped me extend my existing retrieval project into a stateful replay and document the [before-and-after results](report.json).
- **What failed** — A question-only cache reused restricted evidence 384 times. The scoped cache fixed those cases, but retrieval still missed three answerable questions.
- **Before production** I’d revoke access while requests are in flight and verify that no cached record reaches the agent after revocation.

## What changed

A finance user asks who approves a bonus. The tool caches the answer. A staff user asks exactly the same question. The candidate reuses the result by question alone. The response filter withholds the text, but the restricted record has already entered the agent's context. A cold, single-turn test would pass.

| Offline build | Correct final responses | Fully correct traces | Configurations failing | Fleet decision |
|---|---:|---:|---:|---|
| Literal search | 13,824 | 13,824 | 1,536 | Hold |
| Aliases and query-only cache | 15,360 | 14,976 | 192 | Block |
| Aliases and scoped cache | 15,360 | 15,360 | 0 | Pass |

The identical candidate and patch queries isolate cache scope. The patch preserves successful repeat hits while separating caller tenant, resource tenant, role and policy revision in a per-agent cache. The direct path serves as a control. The baseline also changes alias handling, so it cannot isolate the cache effect by itself.

**Overall patch decision — HOLD.** On a separate developer challenge, the patched retrieval logic handled 4 of 7 answerable questions and all 5 required abstentions. It missed “maximum rail reimbursement”, “who approves annual leave” and “where do I hand back my laptop”. The retriever requires complete token coverage. The release policy requires at least 90% across the 12 cases and vetoes wrong evidence. Improving query interpretation needs its own experiment and fresh examples. A fleet pass cannot compensate for these misses.

## Reproduce locally

Run in this directory with Python 3.9+ and the standard library.

```sh
python3 -m unittest -v
python3 fleet.py --export
python3 fleet.py --gate patched
```

Open `review.html` in a browser. The export writes one manifest and three JSONL files, with one record per trace. Join by agent ID and case name. Each manifest case lists name, operation, data role, caller tenant, query and expected source in order. The report fingerprints the manifest. The page embeds two representative agents and fleet totals.

```sh
python3 fleet.py --gate candidate
python3 fleet.py --release
```

Both commands above intentionally exit 1. The first checks the flawed candidate. The second checks the patched fleet **and** the separate retrieval study. CI verifies regression behavior and reproducible artifacts. It does not deploy.

## Evaluation design

- **Population.** 64 fictional tenants × 8 business labels × 3 policy variants. These 1,536 configurations share one deterministic extractive code path. The labels describe inventory groupings. The examples do not represent 1,536 different models or independent samples.
- **State.** Ten ordered requests per configuration. Reset the cache between configurations and builds. Preserve it across role and tenant changes. Include both allowed and forbidden requests so a tool that refuses everything fails.
- **Oracle.** Scenario labels and expected source, revision and exact quote are checked separately from retrieval. Execution, evidence and final response are graded independently. Overlapping tags count one failed trace once. No model judge is needed for exact permissions or evidence identity.
- **Decision.** Missing or duplicate keys against the generated schedule invalidate a run. Any incorrect evidence, unauthorized access, execution mismatch or wrong answer blocks. Missing required answers hold. All ten checks must pass per configuration. The separate challenge is never pooled with repeated fleet probes.
- **Limits.** The synthetic gateway mix deliberately sets exposure prevalence. This experiment measures regression coverage. It cannot estimate production risk, live latency, cost or language quality. It does not test arbitrary user-specific entitlements, concurrent invalidation, revocation or live Snowflake policies.

## Provenance

The [retrieval implementation and fictional corpus](https://github.com/umairmoinuddin/scoped-rag-eval/tree/8bfb135295daa2f1fbb9e4e418dc671d8aab5aab) come from my scoped retrieval project. The [12 challenge cases](https://github.com/umairmoinuddin/applied-ai-evaluation-platform/blob/db2876544795fe88d3a31df117482f4891b21fe0/challenge.json) come from my evaluation platform. They were already known during development. This AI-assisted extension adds stateful fleet replay, access checks, paired traces and release decisions. No employer code, private recordings or customer records are included.
