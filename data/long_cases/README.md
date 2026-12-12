# Long-form synthetic examples

`PA-4001` is a 12-page, image-only faxed prior-authorization packet for a total knee replacement
(policy `TKA-01`, CPT 27447). All people, providers and results are fictional.

Regenerate with `python data/make_long_case.py` (needs `requirements-ocr.txt` for Pillow).

It is kept out of `data/scans/` and `data/requests.jsonl` on purpose, so the eval set (12 requests) and
the scan-count test are unchanged. The web app lists it with the other sample cases; from the CLI:

    python -m pa_engine.cli --scan data/long_cases/PA-4001.pdf

**Gold labels:** all four criteria MET, decision APPROVE.

**What makes it hard** (the latest records supersede older ones, and the evidence is deep in the packet):

| Criterion | Misleading text | What is actually true |
| --- | --- | --- |
| RADIOGRAPHIC_OA | 2023 and 2024 notes say "mild degenerative changes", "Kellgren-Lawrence grade 2" (and grade 2 for the LEFT knee in every report) | 2026-09-14 report: right knee Kellgren-Lawrence grade 4, bone-on-bone |
| FAILED_CONSERVATIVE | 2023: "No prior injections"; "declined physical therapy at this time" | Later: 24 PT visits over 12 weeks, 3 steroid injections, hyaluronic acid series, brace, NSAIDs, weight loss |
| FUNCTIONAL_LIMITATION | 2023: "reported no functional limitation in her activities of daily living" | 2026: cane, one-block limit, stairs one step at a time, unable to stand 10 minutes |
| BMI_UNDER_40 | Eight earlier BMI values are 39.6 to 41.4, several above 40 | Most recent (2026-10-05) BMI 36.7 |
