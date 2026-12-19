"""Offline, reproducible claim-to-evidence retrieval and verdict aggregation."""

from __future__ import annotations

import argparse
import json
import math
import re
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable, Literal

Label = Literal["support", "contradict", "insufficient_evidence"]

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "in", "is",
    "it", "of", "on", "or", "that", "the", "this", "to", "was", "were", "with",
}


@dataclass(frozen=True)
class Evidence:
    id: str
    text: str
    source: str
    label: Label = "insufficient_evidence"
    url: str = ""


@dataclass(frozen=True)
class RetrievedEvidence:
    evidence: Evidence
    score: float


@dataclass(frozen=True)
class Verdict:
    label: Label
    confidence: float
    conflict: float
    evidence_count: int


def _tokens(text: str) -> list[str]:
    return [word for word in re.findall(r"[a-z0-9]+", text.lower()) if word not in STOPWORDS]


class LocalEvidenceRetriever:
    """Dependency-free TF-IDF cosine retrieval over a supplied evidence set."""

    def __init__(self, evidence: Iterable[Evidence]):
        self.evidence = list(evidence)
        self.document_frequency: Counter[str] = Counter()
        self.document_tokens = [_tokens(item.text) for item in self.evidence]
        for tokens in self.document_tokens:
            self.document_frequency.update(set(tokens))

    def search(self, claim: str, limit: int = 5) -> list[RetrievedEvidence]:
        if limit <= 0:
            return []
        query_tokens = _tokens(claim)
        query = self._vector(query_tokens)
        ranked = [
            RetrievedEvidence(item, round(self._cosine(query, self._vector(tokens)), 6))
            for item, tokens in zip(self.evidence, self.document_tokens)
        ]
        return [item for item in sorted(ranked, key=lambda result: result.score, reverse=True) if item.score > 0][:limit]

    def _vector(self, tokens: list[str]) -> dict[str, float]:
        if not tokens:
            return {}
        counts = Counter(tokens)
        total_documents = max(len(self.evidence), 1)
        return {
            token: (count / len(tokens)) * (math.log((total_documents + 1) / (self.document_frequency[token] + 1)) + 1)
            for token, count in counts.items()
        }

    @staticmethod
    def _cosine(left: dict[str, float], right: dict[str, float]) -> float:
        if not left or not right:
            return 0.0
        numerator = sum(value * right.get(token, 0.0) for token, value in left.items())
        left_norm = math.sqrt(sum(value * value for value in left.values()))
        right_norm = math.sqrt(sum(value * value for value in right.values()))
        return numerator / (left_norm * right_norm) if left_norm and right_norm else 0.0


def aggregate_verdict(results: Iterable[RetrievedEvidence], min_score: float = 0.08) -> Verdict:
    usable = [item for item in results if item.score >= min_score]
    if not usable:
        return Verdict("insufficient_evidence", 0.0, 0.0, 0)

    weights: Counter[str] = Counter()
    for item in usable:
        if item.evidence.label != "insufficient_evidence":
            weights[item.evidence.label] += item.score
    support, contradict = weights["support"], weights["contradict"]
    decisive = support + contradict
    if decisive == 0:
        return Verdict("insufficient_evidence", 0.0, 0.0, len(usable))
    conflict = min(support, contradict) / decisive
    winner = "support" if support >= contradict else "contradict"
    confidence = abs(support - contradict) / decisive
    if confidence < 0.2:
        return Verdict("insufficient_evidence", round(confidence, 3), round(conflict, 3), len(usable))
    return Verdict(winner, round(confidence, 3), round(conflict, 3), len(usable))


def load_benchmark(path: str | Path) -> list[dict]:
    with Path(path).open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def evaluate(records: Iterable[dict], limit: int = 5) -> dict:
    rows = list(records)
    correct = 0
    reports = []
    corpus = {
        item["id"]: Evidence(**item)
        for record in rows
        for item in record["evidence"]
    }
    global_retriever = LocalEvidenceRetriever(corpus.values())
    top_1_hits = 0
    top_3_hits = 0
    for record in rows:
        evidence = [Evidence(**item) for item in record["evidence"]]
        retrieved = LocalEvidenceRetriever(evidence).search(record["claim"], limit)
        verdict = aggregate_verdict(retrieved)
        relevant_ids = {item.id for item in evidence}
        global_top_1 = global_retriever.search(record["claim"], 1)
        global_top_3 = global_retriever.search(record["claim"], 3)
        top_1_hits += bool({item.evidence.id for item in global_top_1} & relevant_ids)
        top_3_hits += bool({item.evidence.id for item in global_top_3} & relevant_ids)
        correct += verdict.label == record["expected_label"]
        reports.append({"id": record["id"], "expected_label": record["expected_label"], "verdict": asdict(verdict)})
    total = len(rows)
    metrics = {
        "verdict_accuracy": round(correct / total, 3) if total else 0.0,
        "retrieval_recall_at_1": round(top_1_hits / total, 3) if total else 0.0,
        "retrieval_recall_at_3": round(top_3_hits / total, 3) if total else 0.0,
        "conflict_cases": sum(item["verdict"]["conflict"] > 0 for item in reports),
    }
    return {"records": total, "accuracy": metrics["verdict_accuracy"], "metrics": metrics, "reports": reports}


def render_results_table(report: dict) -> str:
    """Render the benchmark summary as Markdown for GitHub and reports."""
    metrics = report["metrics"]
    return "\n".join(
        [
            "# EvidenceTrace benchmark results",
            "",
            "| Metric | Value |",
            "| --- | ---: |",
            f"| Records | {report['records']} |",
            f"| Verdict accuracy | {metrics['verdict_accuracy']:.3f} |",
            f"| Retrieval recall@1 | {metrics['retrieval_recall_at_1']:.3f} |",
            f"| Retrieval recall@3 | {metrics['retrieval_recall_at_3']:.3f} |",
            f"| Conflict cases | {metrics['conflict_cases']} |",
            "",
            "This starter benchmark is hand-labelled and small; these figures are reproducibility checks, not general performance claims.",
            "",
        ]
    )


def evaluate_benchmark_file(path: str | Path, output: str | Path | None = None) -> dict:
    """Evaluate a JSONL benchmark and optionally persist its report."""
    report = evaluate(load_benchmark(path))
    report["benchmark"] = str(path)
    if output:
        output_path = Path(output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        output_path.with_suffix(".md").write_text(render_results_table(report), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate the local EvidenceTrace benchmark.")
    parser.add_argument("--benchmark", default="data/benchmark/sample_claims.jsonl")
    parser.add_argument("--output", default="data/processed/evidence_trace/report.json")
    args = parser.parse_args()
    report = evaluate_benchmark_file(args.benchmark, args.output)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
