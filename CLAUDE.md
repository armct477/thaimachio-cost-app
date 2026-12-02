# Thaimachio Cost App

Turns scanned Thai Machio PD packages (job detail form, job order, cutting orders, packing lists) into the costing workbook
`Output\Thaimachio Cost Workbook.xlsx` plus printable cost-sheet PDFs per month. There is one reviewer (the user).
The local app (`Start Review.bat` → http://127.0.0.1:8765) has three tabs: **Review** (one low-confidence reading at a
time), **Pricing** (recommended price for a new job from past jobs) and **Ask** (chat with Claude over the data).
**All outputs are English only** (user's decision): Thai from the scans, Cost69F, PO.xlsx and the Inventory Map is translated
through `Settings\english.json`; the audit fails if any Thai is left in the workbook.
Python: `python -I <script>` (pymupdf, openpyxl, PIL, numpy installed). Excel is installed and is used through COM by the .ps1 steps.

## Folders
| Folder | What lives there |
|---|---|
| `Inbox\` | New scans (PDF) waiting to be read or reviewed |
| `Processed\` | Scans that are read, reviewed and in the workbook (moved by Finalize) |
| `Output\` | The one current workbook and `Cost Sheets <Mon YY>.pdf`; `Output\Archive\` keeps every earlier version |
| `Reference\` | `PO.xlsx` (fabric prices, col M), Inventory Map (descriptions/prices), `Cost69F.xlsx`, `Cost 67_Sample.xlsx` |
| `Settings\` | Editable rules and answers: `names.json` (sales/supplier names), `policy.json` (auto-accept, tolerance), `materials.json` (PO overrides, extra materials), `confirmations.json` (every answer from the review page), `english.json` (Thai → English: `exact` strings + `glossary` words) |
| `Data\` | `history.db` (SQLite, English): `jobs` (382 costed jobs from Cost69F, per-piece costs), `job_fabrics`, `job_sizes`, `po_lines` (PO.xlsx), `cutting_orders`/`stacks`/`sizes` (scanned PDs), view `monthly`; `backtest.json` (pricing accuracy). Rebuilt by Finalize and on app start when a source changed (`Pipeline\history.py`) |
| `Review\` | `queue.json` + `snips\` — what the review page shows |
| `Labels\` | `labels.db` (+ `labels.csv`, `images\`): every image/label pair the user confirmed — reading examples and accuracy |
| `Pipeline\` | The code. `pdin\pd_<scan>.py` = one transcription per scan; `pdin\CONVENTIONS.md` = reading rules |

## Everyday flow
1. User drops scans into `Inbox\` and asks "process the inbox" (or `/process-inbox`).
2. Claude reads them (below) → review queue refreshed.
3. User double-clicks `Start Review.bat` → http://127.0.0.1:8765/ → answers items one at a time → **Finalize**.
4. Finalize (`Pipeline\finalize.py`): rebuild → lookups in Excel (0 formula errors required) → audit (0 workbook issues
   required) → cost PDFs → archive old workbook → replace current (or save "(updated …)" if Excel has it open) →
   move fully reviewed scans to `Processed\` → refresh queue.

## Processing the inbox
**In the app (default):** the Review tab's **Read N new scans** button runs `Pipeline\reader.py` — a Claude API agent
(`claude-opus-5-5`, effort high) that gets every page image plus past corrections from the labels DB as examples, and uses
tools `view_region` (zoomed crop), `check_sheet` (stacks − leftover = NT, pcs = plies × mark), `lookup_code`, `lookup_po`
and `submit_transcription` (validated; problems go back to Claude; writes `pdin\pd_<scan>.py` and merges its Thai→English
pairs into `Settings\english.json`). A scan whose PD already exists is held in `Review\held\` for the user. CLI:
`python -I Pipeline\reader.py` (whole Inbox) or `reader.py SCAN.pdf --out DIR` (one scan into another folder, e.g. for evaluation).

**By hand in Claude Code (fallback, when asked to "process the inbox" here):**
1. `python -I Pipeline\reading_guide.py` — lists the Inbox scans with no transcription yet and the confusions/examples
   learned from earlier corrections. If none are left to read, say so and stop.
2. For each new scan start one agent (in parallel) with: the scan path, `Pipeline\pdin\CONVENTIONS.md` to read first,
   the reading-guide output, `Reference\` for code/PO checks, a private work folder `Pipeline\_work\read_<scan>\`,
   and the output path `Pipeline\pdin\pd_<scan stem>.py`. The agent must include `page_index` and run the self-check.
3. Check each file yourself: it imports, has one `PD` dict, `pd` matches the blue mark, pcs = plies × mark, every sheet's
   `recon_diff` is reported, codes exist in the Inventory Map / PO.xlsx. A scan that belongs to a PD already in
   `pdin\` (more sheets of the same PD) is a merge question — ask the user before overwriting anything.
4. `python -I Pipeline\english.py --pending` — lists Thai text in the new transcriptions with no English yet. Add each to
   `Settings\english.json` → `exact` (names: use the existing romanisation, use the existing romanisation; brands: official spelling).
5. `python -I Pipeline\review_queue.py` and report: items to review, sheets that add up, readings trusted without review.
6. Tell the user to open `Start Review.bat`. Do not run Finalize unless asked.

## Pricing and Ask
- `Pipeline\pricing.py`: comparable past jobs (garment type, sleeve, decoration, fabric code/family, customer, quantity,
  recency) → cost bottom-up (body-fabric kg per ordered piece × latest PO price; labour, trims, print/embroidery = weighted
  medians or the user's quote) → price = cost ÷ (1 − comparables' margin). `python -I Pipeline\pricing.py --backtest`
  re-scores it on every past job (left out in turn); the Pricing tab shows that accuracy.
- `Pipeline\chat.py`: Claude API (`claude-opus-5-5`, effort medium, prompt caching, server-side refusal fallback) with local
  tools `query_data` (read-only SQL on history.db), `make_chart`, `recommend_price`, `save_csv` (→ `Output\Analysis\`).
  API key: `ANTHROPIC_API_KEY` or the key the user saves in the Ask tab (stored in `%LOCALAPPDATA%\ThaimachioCostApp\`,
  outside OneDrive). Never enter a key for the user. Each answer shows its approximate cost.
- **AI connection (Ask → AI settings):** "My Claude subscription" runs the user's own Claude Code headless (`claude_code.py`:
  `claude -p --tools "" --allowedTools mcp__tm__* --permission-mode dontAsk --strict-mcp-config`, API key removed from
  the child env) with the app's tools served by `mcp_tools.py` (same `reader.ReadSession` / `chat.run_tool` as the API
  route). Choice saved in `%LOCALAPPDATA%\ThaimachioCostApp\ai_backend.txt`; default = API key if one exists, else the
  subscription. Terms: subscription login is for the subscriber's own use of Claude Code; anything offered to others must
  use API keys. If Claude Code's sign-in expires, the user runs `claude auth login` once.

## Shared team repo (anonymised)
`Tools\publish_repo.ps1` rebuilds `..\thaimachio-cost-app` (private GitHub repo for the user's teammates): `make_public_repo.py`
copies the code and replaces customer / brand / staff / supplier / mill names with pseudonyms (user chose "names only":
company name and prices stay), regenerates Reference files and history.db, then Finalize runs in the copy,
`sanitize_xlsx.py` strips Excel author/path metadata and `leak_scan.py` searches every file (incl. xlsx/db/pdf) for real
names, Thai names and personal paths — it must report 0 hits before committing. Never copy scans, Labels, Review, Cost69F
or the original Reference files into the repo. Commit from that folder with the GitHub no-reply identity.

## Rules to keep
- Answers live only in `Settings\confirmations.json` (written by the review page); never hand-edit `Output\` workbooks.
- Auto-accept: stack weights on a sheet where stacks − leftover = NT (±0.005 kg) are trusted; only flagged stacks on
  sheets that don't add up, plus NT, typed values, POs, extra quantities and inferred items are queued.
- Name lists and conventions: `Settings\names.json`, `Pipeline\pdin\CONVENTIONS.md`.
- Test without touching real data: set `TM_SETTINGS`, `TM_LABELS`, `TM_REVIEW` (and for Finalize also `TM_OUTPUT`,
  `TM_INBOX`, `TM_PROCESSED`, `TM_DATA`) to folders under `Pipeline\_work\`, plus `TM_PORT=8766`; `Pipeline\regress.py <new> <reference>` compares two workbooks cell by cell.

## Shared (anonymised) copy
This repo is an anonymised export: names are pseudonyms, scans / Cost69F.xlsx / original reference files are not included, so `history.py` refreshes only the scanned-PD tables of `Data/history.db`.
