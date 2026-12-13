# UAT-03 Evidence Ledger

**Status: Implemented as an evidence inventory; source verification and sign-off remain Pending.**

This ledger was generated from the five approved card JSON files, `poc/data/analyst_view.json`, `poc/data/analyst_notes.json`, and `poc/data/trinity_notes.json`. It records 127 Research Card claims, 5 analyst boxes, 54 analyst-note statements used by the AI, and 14 source/asset rights records. Each claim row includes its source reference metadata where available.

See [UAT03_EVIDENCE_LEDGER.csv](UAT03_EVIDENCE_LEDGER.csv). Citation IDs in the five cards resolve to citation metadata in their card JSON files; this structural check does not establish that the cited text supports each claim.

The inventory was generated from commit `08f4aa0f3099ad624670c525f9b46e167ec670ee`. The UAT report tested PR #36 at `5f16bd3`, nine commits ahead; the audited card and analyst-data paths listed above have no diff between those revisions.

## What is and is not confirmed

- The card JSON files say `approval_status: approved` and record a card-level reviewer and date. Those fields are not a per-claim audit trail.
- The ledger has not been manually compared claim-by-claim with the original PDFs. Rows are therefore marked Pending; do not treat the ledger inventory as verification or retain a broad “reviewed” label as proof of every claim.
- Analyst notes identify source documents, dates, pages, and URLs, but the note files themselves say the transcriptions should be checked against the PDFs.
- On 13 December 2026, the user said “สามารถใช้ได้เลย” in the context of Trinity research. The repository does not record the authorizing party or whether that permission covers public display, AI processing, LINE, or MCP. The statement is recorded as user-provided context, not independent proof of rights. One Report reuse terms and logo/brand asset permissions are not evidenced here.
- The latest Google Doc could not be read during this review; the fetch returned an unsupported-browser shell rather than the document contents.

## To close UAT-03

1. A designated human reviewer compares each Pending claim and analyst-box value with its cited original source, recording reviewer, date, and result in the CSV.
2. Record the permission source and allowed uses for each One Report, Trinity research document, and logo/brand asset. Keep unresolved scope Pending.
3. Update or narrow the on-card reviewer label to match the verified claims. Do not mark the UAT item Validated until the source checks and rights records are complete.

The card badge now says “อ้างอิงจากเอกสารต้นทาง”; citations and card data are unchanged. This does not change the UAT-01 policy or the UAT-02 status supplied by the team.
