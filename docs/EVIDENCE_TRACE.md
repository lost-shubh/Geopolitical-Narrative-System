# EvidenceTrace (offline MVP)

EvidenceTrace is a reproducible claim-to-evidence baseline for this repository. It does not call an LLM, paid API, or external service.

It retrieves locally supplied evidence with TF-IDF cosine similarity, then aggregates only human-labelled evidence into `support`, `contradict`, or `insufficient_evidence`. Retrieval is not proof: a verdict is only as reliable as the labelled evidence supplied to it.

## Run

```powershell
python -m src.evidence_trace
```

This evaluates `data/benchmark/sample_claims.jsonl` and writes `data/processed/evidence_trace/report.json`.

The JSON report and matching Markdown table include verdict accuracy, retrieval recall@1/3 against the combined evidence corpus, and conflict cases. These are reproducibility metrics for the checked-in benchmark, not a general accuracy claim.

Run the primary-source benchmark:

```powershell
python -m src.evidence_trace --benchmark data/benchmark/primary_source_claims.jsonl --output data/processed/evidence_trace/primary_source_report.json
```

Stage 4 can record the same benchmark report alongside its normal claim-verification output:

```powershell
python -m src.pipeline.stage4_fact_discovery --evidence-benchmark data/benchmark/primary_source_claims.jsonl
```

## Interactive demo

```powershell
streamlit run run_evidence_demo.py
```

Choose any benchmark claim to see its verdict, confidence, conflict score, retrieved evidence and primary-source links. The page runs entirely locally.

## Benchmark format

Each JSONL row contains `id`, `claim`, `expected_label`, and an `evidence` list. Every evidence item needs `id`, `text`, `source`, and a human-assigned `label`. `url` is optional.

`sample_claims.jsonl` is synthetic. `primary_source_claims.jsonl` is a 30-record, hand-labelled smoke-test set using NATO, UN, EU, AU and ASEAN primary-source URLs. It is not a broad accuracy claim or a substitute for independent annotation.

## Next research milestone

Create a versioned real benchmark with at least two independent annotators, retain exact source excerpts and URLs, measure retrieval recall separately from verdict accuracy, and publish error cases.
