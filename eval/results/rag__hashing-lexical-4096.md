# RAG eval on long cases (embedder: hashing-lexical-4096, top_k=5)

| Request | Extractor | Decision (gold) | Criteria correct | Recall@k | Prompt chars |
| --- | --- | --- | --- | --- | --- |
| PA-5001 | keyword (whole chart) | PEND_CLINICAL_REVIEW (APPROVE) | 8/19 | - | - |
| PA-5001 | rag + keyword judge | PEND_CLINICAL_REVIEW (APPROVE) | 13/19 | 13/18 | - |
