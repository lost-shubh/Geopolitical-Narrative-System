"""Launch the local, zero-cost EvidenceTrace demo."""

from pathlib import Path

import streamlit as st

from src.evidence_trace import Evidence, LocalEvidenceRetriever, aggregate_verdict, load_benchmark


BENCHMARK = Path("data/benchmark/primary_source_claims.jsonl")


def main() -> None:
    st.set_page_config(page_title="EvidenceTrace", page_icon="🔎", layout="wide")
    st.title("🔎 EvidenceTrace")
    st.caption("Offline evidence retrieval and transparent verdict aggregation — no API key or paid model.")

    records = load_benchmark(BENCHMARK)
    selected_id = st.selectbox("Choose a cited benchmark claim", [record["id"] for record in records])
    record = next(item for item in records if item["id"] == selected_id)
    st.subheader(record["claim"])

    evidence = [Evidence(**item) for item in record["evidence"]]
    retrieved = LocalEvidenceRetriever(evidence).search(record["claim"])
    verdict = aggregate_verdict(retrieved)

    left, middle, right = st.columns(3)
    left.metric("Verdict", verdict.label.replace("_", " ").title())
    middle.metric("Confidence", f"{verdict.confidence:.0%}")
    right.metric("Conflict", f"{verdict.conflict:.0%}")

    st.subheader("Retrieved evidence")
    for item in retrieved:
        source = item.evidence.source
        link = f" ([source]({item.evidence.url}))" if item.evidence.url else ""
        st.markdown(f"**{source}** · relevance `{item.score:.3f}` · label `{item.evidence.label}`{link}")
        st.write(item.evidence.text)

    st.info(
        "This is a small hand-labelled benchmark. The verdict is only as reliable as its evidence labels; "
        "it is not a general fact-checking claim."
    )


if __name__ == "__main__":
    main()
