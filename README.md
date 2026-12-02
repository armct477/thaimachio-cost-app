# Thai Machio Cost App — agentic costing from handwritten cutting orders

**Problem.** Thai Machio Co., Ltd. (garment manufacturer, Thailand) costs every production order (PD) by hand: handwritten
Thai cutting orders (stack weights, net weight, pieces cut), job forms and supplier packing lists are re-typed into Excel
cost sheets, and new jobs are priced from memory. It is slow, error-prone and leaves no structured history.

**Solution.** A local web app with three tabs:

| Tab | What it does | AI |
|---|---|---|
| **Review** | *Read new scans* → a Claude agent transcribes each scanned PD; only uncertain readings are queued for a person, one at a time with a close-up; **Finalize** rebuilds the Excel workbook + cost-sheet PDFs | Claude API agent with vision + tools; human-in-the-loop |
| **Pricing** | Recommended selling price for a new job (garment, sleeve, qty, fabric code, print/embroidery, customer) | comparable-jobs model on 382 past jobs |
| **Ask** | Chat over the data: questions → SQL → charts / CSV / price recommendations | Claude API agent with tools |

## Architecture
```
Inbox/*.pdf ──► reader.py (Claude agent)                        Settings/*.json (rules, names, answers, Thai→English)
                 tools: view_region · check_sheet ·                     │
                 lookup_code · lookup_po · submit_transcription         ▼
                        │                                  review_queue.py ──► Review tab (snippet, suggestions,
                        ▼                                       ▲               live "sheet adds up" check)
               Pipeline/pdin/pd_<scan>.py ──► pdmodel.py ───────┘                       │ answers.py
                                                  │                                       ▼
                                                  ▼                         Settings/confirmations.json + Labels/ (image/label pairs
             finalize.py: build_multi.py → add_lookup_multi.ps1 (Excel)       = few-shot examples for the reader)
                          → audit_multi.py (518 checks, English-only) → export_cost.ps1 (PDF)
                                                  │
                                                  ▼
             Output/Thaimachio Cost Workbook.xlsx + Cost Sheets <Mon YY>.pdf      history.py → Data/history.db
                                                                                      ├── pricing.py  (Pricing tab)
                                                                                      └── chat.py     (Ask tab, Claude agent)
```
Key design choices: the **reconciliation rule** (Σ stack weights − leftover = NT; pieces = plies × mark) is both the
agent's self-check tool and the auto-accept rule (readings on sheets that add up are trusted, so people only review the
rest); every human answer becomes a labelled example for the next reading; all outputs are English via
`Settings/english.json`; Claude calls use `claude-opus-5-5` (effort high for reading, medium for chat), prompt caching
and server-side refusal fallback.

## Setup
```bash
pip install -r requirements.txt          # Python 3.11+
python Pipeline/app.py                   # → http://127.0.0.1:8765   (Windows: double-click "Start Review.bat")
git config core.hooksPath .githooks      # privacy guard (see "Demo with a real scan")
```
- **AI connection** (needed for *Read new scans* and *Ask*; Ask → *AI settings*), either:
  - **your own Claude subscription** through your own Claude Code install (`claude auth login` once) — no API bill, uses
    your plan's limits; Anthropic's terms allow subscription sign-in only for your own use, so each person uses their own
    login, never a shared one; or
  - **an API key** (`ANTHROPIC_API_KEY` or paste it in AI settings; saved in your user app-data folder, never in the repo),
    billed per use — required for anything offered to other people. Cost is shown per answer / per scan.
- **Finalize** (workbook + PDFs) uses Excel through COM → Windows with Microsoft Excel. Pricing, Ask, Review and the
  reading agent work on any OS.

## What is in this repo (anonymised)
The real scans, handwriting crops, the company's costing workbook (Cost69F.xlsx), PO list and inventory map are
confidential and **not included**. Customer, brand, staff, print/embroidery-supplier and fabric-mill names are replaced by
pseudonyms (`Customer 007`, `Sales C`, `Supplier 05`, `Mill 12`); prices and quantities are real. Included:
`Data/history.db` (382 costed jobs, PO lines, 5 transcribed PDs), anonymised `Reference/` files with the same layout the
code expects, the 5 PD transcriptions in `Pipeline/pdin/`, and `Output/` (workbook + cost sheets built from them).
Without scans the Review tab has no close-ups and *Read new scans* needs a scan in `Inbox/` — see the privacy rules below.

## Demo with a real scan — privacy rules
This copy runs in **demo mode** (file `DEMO_MODE`): everything the app writes — transcriptions of new scans, review
answers, translations, the rebuilt workbook, history.db, review files — goes to `Demo/`, which git ignores. While reading a
scan, Claude is told to write placeholders (`Demo Customer`, `Demo Sales`, `Demo Supplier`, `Demo Mill`, `[customer]` in notes)
and no Thai; a transcription that still contains Thai is sent back, and after 4 tries it is held in `Demo/Review/held/`,
never used.

**Before your first commit, turn on the privacy guard:** `git config core.hooksPath .githooks`. It blocks commits that
contain `Demo/`, `Inbox/`, `Processed/`, `Labels/` or `Review/` files, images/PDFs outside `Output/`, new Thai text, or
edits to `Data/`, `Reference/` or `Output/`. The same check runs on GitHub for every push (`.github/workflows/privacy.yml`).

Limits — please read:
- **Best practice: demo real data on the owner's private app**, and use this copy with the anonymised data.
- A scan you read here is **sent to the Claude API** (Anthropic) to be transcribed — only do this with the company's OK.
- The placeholders rely on Claude following instructions; the automatic checks catch Thai text and known file types,
  but **not a real name written in English letters** (e.g. a new customer spelled in English on the sheet). Look at
  `Demo/pdin/` before showing it, and never copy files from `Demo/` into committed folders.
- The scan itself and Claude's zoomed crops stay on your computer in `Inbox/` / memory; delete the scan after the demo.

## Results so far
- Transcription: first readings correct for 91% of 77 reviewed values; 31/35 cutting orders reconcile exactly; audit 518/518.
- Pricing (leave-one-out on 382 jobs): recommended price within ±10% of the price actually charged for 47% of jobs,
  ±20% for 63% (median error 12%).
- Not yet measured: the in-app reading agent end-to-end against the reviewed answers (evaluation harness is next).

## Files
`Pipeline/app.py` server · `ui/index.html` UI · `reader.py` reading agent · `chat.py` Ask agent · `pricing.py` ·
`history.py` · `pdmodel.py` data model · `build_multi.py` workbook · `audit_multi.py` independent checks ·
`english.py` translation · `review_queue.py` / `answers.py` review loop · `pdin/CONVENTIONS.md` reading rules ·
`CLAUDE.md` operating notes for Claude Code.
