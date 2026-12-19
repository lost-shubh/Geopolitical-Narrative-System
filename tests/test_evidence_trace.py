from pathlib import Path

from src.evidence_trace import Evidence, LocalEvidenceRetriever, RetrievedEvidence, aggregate_verdict, evaluate, evaluate_benchmark_file, render_results_table


def test_retriever_ranks_the_matching_evidence_first():
    evidence = [
        Evidence("a", "The coastal treaty entered force in 2024.", "record", "support"),
        Evidence("b", "Mountain rainfall increased during the season.", "weather", "support"),
    ]
    result = LocalEvidenceRetriever(evidence).search("When did the coastal treaty enter force?")
    assert result[0].evidence.id == "a"


def test_aggregate_marks_conflicting_evidence_as_insufficient():
    items = [
        RetrievedEvidence(Evidence("a", "x", "s", "support"), 0.9),
        RetrievedEvidence(Evidence("b", "x", "s", "contradict"), 0.8),
    ]
    verdict = aggregate_verdict(items)
    assert verdict.label == "insufficient_evidence"
    assert verdict.conflict > 0.4


def test_evaluation_scores_a_small_labelled_benchmark():
    records = [{
        "id": "case", "claim": "Orbit reached Mars.", "expected_label": "support",
        "evidence": [{"id": "a", "text": "Orbit reached Mars.", "source": "log", "label": "support"}],
    }]
    assert evaluate(records)["accuracy"] == 1.0


def test_primary_source_benchmark_is_reproducible(tmp_path):
    report = evaluate_benchmark_file(
        Path("data/benchmark/primary_source_claims.jsonl"),
        tmp_path / "report.json",
    )
    assert report["records"] == 30
    assert report["accuracy"] == 1.0
    assert report["metrics"]["retrieval_recall_at_3"] >= report["metrics"]["retrieval_recall_at_1"]
    assert (tmp_path / "report.md").exists()
    assert "Retrieval recall@1" in render_results_table(report)
