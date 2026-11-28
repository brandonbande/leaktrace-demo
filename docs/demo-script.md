# Demo script — main scenario and control cases (use-case PDF, pages 8–9)

Use made-up people only. Start from a fresh demo (Admin → Reset demo → type RESET).

## Main scenario: Chipo edits the memo
| # | Who | Do | Expect |
|---|---|---|---|
| 1 | Admin | Log in. *Council Budget Memo* is listed as v1, published. | 🟢 Published |
| 2 | Chipo | Sign up (chipo@example.com). | Sees the memo at once |
| 3 | Chipo | Documents → Word (.docx) → **Prepare my copy** → Download. | File `Council_Budget_Memo_v1.docx` |
| 4 | Chipo | In Word: delete the *Community facilities* section, change `$1.2m` to `$1.5m`, add a sentence, save. | — |
| 5 | Chipo | **Upload a replacement** → choose the file → **Check my upload**. | “All checks passed” |
| 6 | Chipo | Read the summary. | 1 paragraph deleted, words added, `$1.2m → $1.5m`, highlighted text |
| 7 | Chipo | Note “Updated budget figure” → **Confirm and save**. | “v2 saved” |
| 8 | Auditor | **Change log**. | Chipo's v1 download; *Version accepted* v2 by Chipo, base v1, counts, note, “all checks passed”, hashes |
| 9 | Auditor | **Compare versions** v1 → v2. | Highlighted difference, v2 by Chipo |
| 10 | Auditor | **Verify chain**. | ✅ Chain intact |

## Control cases
| Case | Do | Expect |
|---|---|---|
| Wrong user | Bob signs up, downloads nothing. Bob uploads **Chipo's** downloaded file. | ⛔ “Copy issued to another user.” (flagged in the log) |
| Stale version | Chipo downloads v2. Bob downloads v2, edits, saves v3. Chipo uploads her edit of v2. | ⚠️ “You edited v2; current is v3.” Comparison against both; she may still save |
| Unrelated document | Upload any other text file as a replacement. | ⛔ “This does not match the document.” |
| No fingerprint | Chipo copies her text into a **new blank** document, saves, uploads. | ⛔ “No fingerprint found. Download the current version and edit that copy.” |
| Leaked copy | Tendai downloads v2. Auditor → **Trace a leak** → upload Tendai's file (or paste its text). | “Copy of v2 issued to Tendai” |

Extra check: paste text with all spaces retyped (no fingerprint) into **Trace** → “Attributed leaker not found”.

## PDF run (SPEC-017)
| # | Who | Do | Expect |
|---|---|---|---|
| P1 | Tendai | Documents → **PDF (.pdf)** → **Prepare my copy** → Download. | `Council_Budget_Memo_vN.pdf`; words are not split across lines |
| P2 | Tendai | Upload that PDF unchanged → **Check my upload**. | “All checks passed”, 0 changes → **Cancel** |
| P3 | Bob | Upload **Tendai's** PDF. | ⛔ “Copy issued to another user.” |
| P4 | Auditor | **Trace a leak** → upload Tendai's PDF. | “Copy of vN issued to Tendai” |
| P5 | Chipo | Open her .docx copy in Word or LibreOffice → *Export as PDF* → upload it. | Checks pass (LibreOffice export measured; Word export: record the result) |

> Copy-paste behaviour depends on the channel: see `docs/failure-modes.md`. A leaked **PDF file** is traced; text
> **copied out of** a PDF viewer may lose the fingerprint (poppler-based tools do, measured), and is then reported as
> “Attributed leaker not found”.
