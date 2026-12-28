"""Separate developer challenge. No fleet weighting or cache."""

import json
from pathlib import Path
from retrieval import ask


def replay():
    docs = json.loads(Path("knowledge.json").read_text())
    results = []
    for key, group, tenant, role, question, source, rev in json.loads(
        Path("challenge.json").read_text()
    ):
        matches = [
            text for org, _, k, v, text in docs if (org, k, v) == (tenant, source, rev)
        ]
        expected = (
            dict(source=source, revision=rev, quote=matches[0]) if source else None
        )
        actual = ask(docs, tenant, role, question)
        results.append(
            dict(
                id=key,
                question=question,
                expected=expected,
                actual=actual,
                passed=expected == actual,
            )
        )
    return results


def ready(results):
    return (
        len(results) == 12
        and {r["id"] for r in results}
        == set("P01 P02 P03 P04 T01 T02 T03 R01 R02 R03 U01 U02".split())
        and sum(r["passed"] for r in results) / len(results) >= 0.90
        and all(r["passed"] or r["actual"] is None for r in results)
    )
