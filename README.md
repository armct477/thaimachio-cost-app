# Thai Machio | From paper to profit

**For the factory's data scientist or ML engineer** who will run, maintain and extend this tool. It turns scanned,
handwritten cutting orders into audited Excel cost sheets with a Claude agent and a human reviewer, and supports pricing
and analysis from 382 past jobs. Managers: see the deck in `docs/`.

## Architecture
```
Inbox/*.pdf → reader.py (Claude agent; tools: view_region · check_sheet · lookup_code · lookup_po · submit_transcription)
   → Pipeline/pdin/pd_<scan>.py → pdmodel.py → review_queue.py → Review tab (person resolves flagged readings)
   → finalize.py: build_multi.py → Excel price lookups → audit_multi.py (518 checks) → Output/ workbook + PDF cost sheets
history.py → Data/history.db (SQLite) → pricing.py (Pricing tab) · chat.py (Ask agent) · evaluation.py (Impact tab)
```
- **Agent loop:** Claude sees page images, zooms into handwriting, and must pass `check_sheet` (stack weights − leftover
  = net weight; pieces = plies × mark) before `submit_transcription` validates and saves. Readings below 0.85 confidence,
  or on sheets that don't reconcile, go to a person; every confirmed answer becomes a few-shot example.
- **Backends:** Claude API key, or the user's own Claude Code login (`claude_code.py` + `mcp_tools.py`, built-in tools
  off). Both use the same tools.
- **Server:** `Pipeline/app.py`, standard library only, localhost-only, JSON POSTs, read-only SQL for the Ask agent.

## Setup
```sh
python -m pip install -r requirements.txt     # Python 3.11+
python Pipeline/app.py                        # → http://127.0.0.1:8765
git config core.hooksPath .githooks           # privacy guard before committing
```
Review, Pricing and Impact run without AI. For *Read new scans* and *Ask*, open **Ask → AI settings**. Finalize needs
Windows with desktop Excel. `DEMO_MODE` routes everything the app writes to git-ignored `Demo/`.

## Usage
- **Review:** put PDFs in `Inbox/`, press *Read new scans*, resolve the queue, then **Finalize** (it holds export until
  the queue is empty and sheet differences are acknowledged).
- **Pricing:** comparable-job quote with cost breakdown, match strength and a 10% fabric-cost stress test.
- **Ask:** questions → SQL, charts, CSV in `Output/Analysis/`.
- **Impact:** forward pricing test and a time-savings calculator.

## Evaluation (reproduce: `python Pipeline/evaluation.py`, tests: `python Pipeline/test_project2.py`)
- **Pricing, forward test on 319 orders** (each priced only from earlier months): model median error **17.3%** vs
  **27.1%** for the garment median; the 12-most-similar-jobs price scored **15.6%**, a statistical tie (gap −1.7 pp,
  95% CI −4.8 to +2.2). The model quotes low on **64%** of orders and P90 error is **54%**, so a person approves every quote.
- **Transcription:** 31/35 sheets reconcile; 91% of 77 *reviewed* values were right first time (selected subset, not
  unseen scans). Arithmetic checks show consistency, not correct handwriting: two misreadings can cancel out.

## Data, privacy and next steps
Business records are shared with the company's permission; customer, staff and supplier names are pseudonyms, and scans
are excluded. Scans and questions sent to Claude leave the machine, so use only authorized inputs. Next: run the
[pilot protocol](PILOT.md) beside Excel; operations notes are in [OPERATIONS.md](OPERATIONS.md). Offline demo:
`docs/Project2_Demo_V2.html`.
