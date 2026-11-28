# Failure-mode catalogue (SPEC-002, Ch3 A6)

Living document: add a row whenever the survival matrix or the evaluation finds a weakness.
Measured rows come from `results/survival.csv` (`leaktrace survival status` shows what's left to run).

| # | Failure mode | Evidence | Effect | Handling |
|---|---|---|---|---|
| F1 | **PDF text extraction loses all five alphabet spaces.** Two PDF producers (LibreOffice docx→pdf, PyMuPDF) × two extractors (PyMuPDF, poppler `pdftotext`): every U+2004/2008/2009/202F/205F came back as an ordinary space in all four. | `survival auto`, 2026-11-28 (after D-025): SER = 1.0 in all four rows | Recipient can't be identified from text copied out of a PDF; ownership (F1/F2) still verifies | Abstain: “Attributed leaker not found”. Documented limitation; the web demo offers only .docx/.txt. Alternatives to test: other PDF producers/viewers (manual matrix rows), the 17 candidate spaces of [5] |
| F2 | Unicode normalisation (NFKC) maps the alphabet to U+0020 [24] | Evaluation attack `copy_paste:nfkc_normalise`: 0% identification, 0 false accusations | Same as F1 | Abstain; ownership unaffected |
| F3 | Re-wrapping lines replaces some spaces with line breaks | Evaluation attack `formatting:reflow` | Blind decoding (B1) fails; closed-set alignment and tag decoding of surviving blocks still work | Integrated method tolerates it |
| F4 | Heavy random deletion (50%) scatters symbol loss | Full evaluation 2026-11-28: identification 1–4%, **false accusation 1.2% (10 recipients) and 2.4% (50 recipients)** on the held-out split, above the 1% target; B1 alone accuses in 42–44% | Few complete blocks; alignment scores near chance | Mostly inconclusive. Thresholds were fitted with no 50%-deletion accusations in the tuning split; options: a length- or symbol-count-dependent t1, or a minimum surviving-block requirement. Report as a limitation; don't adjust after seeing test results (Ch3 §3.4.5) |
| F9 | **Shared boilerplate passes ownership.** A different memo built on the same template (same heading, purpose and recommendation paragraphs) matched the seed memo: F2 containment 0.47, F1 0.86 | Manual check 2026-11-28; would also pass the provisional θ2 0.25. Synthetic corpus has little shared boilerplate, so the evaluation understates this | Ownership claim can be wrong for template-heavy documents; recipient attribution still needs that recipient's fingerprint, so no one is named | Add template-sharing documents to the corpus and re-fit; consider excluding shingles common to many registered documents from F2 |
| F8 | **Imperceptibility (SSIM) below target.** The five spaces have different widths in proportional fonts (e.g. U+2009 thin vs U+2004 three-per-em), so rendered lines shift | Full evaluation: minimum SSIM 0.67 (DejaVu Sans, 16 px proxy rendering) vs Ch3 target ≥ 0.99; character count and canonical text unchanged in 100% | Visible spacing differences on close inspection | Report against the target; test with the fonts Word uses; consider a narrower-width alphabet profile from the 17 candidates |
| F5 | A valid tag naming a copy that was never issued (forged with the key, or a registry reset) | Regression test `test_valid_tag_for_unissued_copy_abstains` | Could have fallen back to alignment and accused an issued recipient | Fixed: abstain (D-018) |
| F6 | Word/LibreOffice resave | `survival auto`: python-docx and LibreOffice .docx round trips kept all five spaces (SER 0) | — | Manual check in Microsoft Word still to record |
| F7 | Informed attacker retypes spaces / OCR / collusion | Out of scope (BRD §3.2) | Fingerprint destroyed or mixed | Ownership still verifiable; recipient attribution abstains |

Manual channels still to measure (Sarah, own test accounts only): plain-text editor, VS Code, Microsoft Word,
two PDF viewers, two e-mail clients, Microsoft Teams, WhatsApp Web, Google Docs. For each:
`leaktrace survival make`, pass the file through the channel, then
`leaktrace survival check <received-file> --channel "<name>"`.
