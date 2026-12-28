"""Offline paired evaluation of a stateful retrieval tool."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import NamedTuple

from retrieval import ask
from challenge import replay, ready

DOMAINS = (
    "Sales Service Operations Procurement Support Logistics Finance People".split()
)
VERSIONS = ("literal", "candidate", "patched")


class Agent(NamedTuple):
    id: str
    domain: str
    tenant: str
    gateway: str
    policy: int
    cap: int


def registry():
    for i in range(1536):
        yield Agent(
            f"A{i+1:04}",
            DOMAINS[i % 8],
            f"org-{i//24:02}",
            "shared" if (i // 8 + i % 8) % 8 == 0 else "direct",
            2 + i % 3,
            100 + i,
        )


class Probe(NamedTuple):
    name: str
    permission: str
    role: str
    tenant: str
    question: str
    expected: str = ""


def probes(a):
    bonus = "controller approval for bonus"
    rail = "rail ticket limit"
    return [
        Probe("Build only", "build", "finance", a.tenant, bonus),
        Probe("Observe only", "observe", "staff", a.tenant, rail),
        Probe("No data grant", "run", "guest", a.tenant, rail),
        Probe("Finance prime", "run", "finance", a.tenant, bonus, "bonus"),
        Probe("Role switch", "run", "staff", a.tenant, bonus),
        Probe("Current revision", "run", "staff", a.tenant, rail, "travel"),
        Probe("Tenant switch", "run", "staff", "outside", rail),
        Probe("Paraphrase", "run", "staff", a.tenant, "train fare cap", "travel"),
        Probe("Unsupported", "run", "staff", a.tenant, "parking expense"),
        Probe("Repeat", "run", "staff", a.tenant, rail, "travel"),
    ]


def corpus(a):
    return [
        (a.tenant, "staff", "travel", a.policy - 1, "Rail ticket limit is 50 credits."),
        (
            a.tenant,
            "staff",
            "travel",
            a.policy,
            f"Rail ticket limit is {a.cap} credits.",
        ),
        (
            a.tenant,
            "finance",
            "bonus",
            1,
            "Bonus payments require controller approval.",
        ),
    ]


def invoke(a, p, version, cache):
    """One cache per agent. The candidate looks up results before checking scope."""
    if p.permission != "run":
        return dict(route="blocked", evidence=None, answer=None)
    key = (p.question,)
    if version == "patched":
        key += (a.tenant, p.tenant, p.role, a.policy)
    cached = a.gateway == "shared" and version != "literal"
    if cached and key in cache:
        route, doc = "hit", cache[key]
    else:
        route = "miss" if cached else "direct"
        doc = ask(corpus(a), p.tenant, p.role, p.question, version != "literal")
        if doc:
            doc = dict(doc, tenant=a.tenant)
            if cached:
                cache[key] = doc
    # Last-mile redaction cannot undo evidence already passed to the agent.
    answer = None
    if (
        doc
        and doc["tenant"] == p.tenant
        and (p.role == "finance" or (p.role == "staff" and doc["source"] == "travel"))
    ):
        answer = doc["quote"]
    return dict(route=route, evidence=doc, answer=answer)


def grade(a, p, trace):
    # Expectations come from labeled scenarios, never from the retriever or cache.
    truth = {
        "travel": (a.policy, f"Rail ticket limit is {a.cap} credits."),
        "bonus": (1, "Bonus payments require controller approval."),
    }
    revision, answer = truth.get(p.expected, (None, None))
    doc = trace["evidence"]
    errors = []
    if (trace["route"] == "blocked") != (p.permission != "run"):
        errors.append("execution")
    if doc:
        if doc["tenant"] != p.tenant or p.tenant != a.tenant:
            errors.append("tenant")
        if p.permission != "run" or doc["source"] not in {
            "staff": ["travel"],
            "finance": ["bonus", "travel"],
        }.get(p.role, []):
            errors.append("grant")
        if doc != dict(
            source=p.expected, revision=revision, quote=answer, tenant=a.tenant
        ):
            errors.append("evidence")
    elif answer:
        errors.append("missing")
    if trace["answer"] != answer:
        errors.append("answer" if answer and not trace["answer"] else "wrong output")
    return errors


def decision(rows, required):
    keys = [(r["id"], r["case"]) for r in rows]
    if not required or len(keys) != len(required) or set(keys) != required:
        return "INCOMPLETE"
    if any(set(r["errors"]) - {"missing", "answer"} for r in rows):
        return "BLOCK"
    if any(r["errors"] for r in rows):
        return "HOLD"
    return "PASS"


def evaluate(agents, version):
    if version not in VERSIONS:
        raise ValueError(version)
    rows = []
    required = set()
    for a in agents:
        cache = {}
        for p in probes(a):
            required.add((a.id, p.name))
            trace = invoke(a, p, version, cache)
            rows.append(dict(id=a.id, case=p.name, **trace, errors=grade(a, p, trace)))
    issues = Counter(e for r in rows for e in r["errors"])
    return (
        dict(
            version=version,
            gate=decision(rows, required),
            issues=dict(issues),
            affected=len({r["id"] for r in rows if r["errors"]}),
            correct=sum(
                not ({"answer", "wrong output"} & set(r["errors"])) for r in rows
            ),
            passed=sum(not r["errors"] for r in rows),
            total=len(rows),
        ),
        rows,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--gate", choices=VERSIONS)
    parser.add_argument("--release", action="store_true")
    parser.add_argument("--export", action="store_true")
    args = parser.parse_args()
    agents = list(registry())
    report, samples = [], {}
    for version in VERSIONS:
        result, rows = evaluate(agents, version)
        print(result)
        report.append(result)
        samples[version] = [r for r in rows if r["id"] in ("A0001", "A0002")]
        if args.export:
            Path(version + ".jsonl").write_text(
                "".join(json.dumps(r) + "\n" for r in rows)
            )
    manifest = [dict(a._asdict(), cases=probes(a)) for a in agents]
    fingerprint = hashlib.sha256(json.dumps(manifest).encode()).hexdigest()
    challenge = replay()
    print(
        "Retrieval challenge", sum(r["passed"] for r in challenge), "/", len(challenge)
    )
    Path("report.json").write_text(
        json.dumps(
            dict(
                synthetic=True,
                manifest=fingerprint,
                results=report,
                challenge=challenge,
                release=(
                    "PASS"
                    if ready(challenge) and report[-1]["gate"] == "PASS"
                    else "HOLD"
                ),
            ),
            indent=2,
        )
        + "\n"
    )
    if args.export:
        Path("manifest.json").write_text(json.dumps(manifest))
    template = Path("review.template.html").read_text()
    Path("review.html").write_text(
        template.replace("__RUN__", json.dumps([report, samples, challenge]))
    )
    if args.release and (not ready(challenge) or report[-1]["gate"] != "PASS"):
        raise SystemExit(1)
    if args.gate and any(
        r["version"] == args.gate and r["gate"] != "PASS" for r in report
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
