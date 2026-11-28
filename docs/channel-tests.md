# Manual channel tests (Ch3 A4, SPEC-002)

These rows complete the channel survival matrix, the C0 exit criterion. Only you can run them, because they use your own accounts. They take about an hour in total.

**Rules (Ch3 §3.4.6):** use only your own test accounts and private chats (message yourself, or a chat with only you in it). Never post the test file publicly. The file is fictional filler text.

## 1. Prepare once

```bash
. .venv/bin/activate
leaktrace survival make          # writes results/survival/survival.{txt,docx,pdf} + manifest.json
leaktrace survival status        # lists what's still "not yet run"
```

## 2. For each channel: send it through, save what comes back, check it

The pattern is always the same: **copy the text in → let the channel handle it → copy the text out → save it as a UTF-8 .txt file (or keep the file it gives you) → run `check`.**

| Channel name (type exactly) | Do | Save the result as |
|---|---|---|
| `plain-text editor` | Open `survival.txt` in gedit or Notepad, add and remove one letter, save | the saved `.txt` |
| `VS Code` | Same as above in VS Code (turn on *Editor › Unicode Highlight* to see the spaces) | the saved `.txt` |
| `Microsoft Word` | Open `survival.docx` in Word, make one small edit, save as .docx | the `.docx` |
| `LibreOffice Writer` | Same as above in LibreOffice Writer (interactive, not headless) | the `.docx` |
| `PDF viewer 1` | Open `survival.pdf` in Adobe Acrobat Reader, select all, copy, paste into VS Code, save | `.txt` |
| `PDF viewer 2` | Same with a browser's PDF viewer (Chrome or Edge) | `.txt` |
| `e-mail client 1` | Paste the text of `survival.txt` into a Gmail message to yourself; open the received mail, copy the body, paste into VS Code | `.txt` |
| `e-mail client 2` | Same with Outlook (web or desktop) | `.txt` |
| `Microsoft Teams` | Paste into a chat with yourself, send, copy the sent message back | `.txt` |
| `WhatsApp Web` | Paste into "Message yourself", send, copy the message back | `.txt` |
| `Google Docs` | Upload `survival.docx` to your Drive, open it with Google Docs, then *File › Download › .docx* | the `.docx` |

Then, for each saved result:

```bash
leaktrace survival check path/to/result.txt --channel "WhatsApp Web"
```

The command prints the row and writes it to `results/survival.csv`, replacing that channel's "not yet run" placeholder. Look at `symbol_error_rate`: **0** means every space survived and **1** means all were lost. `replacements` shows what each lost space became.

If a channel cuts off a long message, paste only the first half of the text. `check` aligns what it gets, so a shorter text still gives valid survival rates for the spaces that came through.

## 3. Afterwards

- `leaktrace survival status` should show every channel as `measured`.
- For any channel with a survival rate below 1 for a space, Ch3's decision gate applies. Note the channel and the lost spaces in `docs/failure-modes.md`. If no alphabet works for that channel, record it there as a limitation; don't work around it.
- Tell Claude when the rows are in. The copy-paste attack of the evaluation (`copy_paste:channel:*`) picks them up on the next `leaktrace evaluate` run.
