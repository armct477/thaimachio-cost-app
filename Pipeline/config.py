"""All folder/file locations and the Settings/*.json read/write helpers — the only place paths are defined.
Everything is relative to the app folder (the parent of Pipeline/), so the whole folder can be moved.

Demo mode (the shared/anonymised repo has a DEMO_MODE file in its root): everything the app writes — new transcriptions,
answers, translations, the workbook, history.db, review files, labels — goes to Demo/ (git-ignored), seeded once from
the committed Settings/Data/Output, so demos with real scans never touch committed files."""
import io, json, os, glob, shutil

PIPELINE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(PIPELINE)
DEMO = os.path.exists(os.path.join(ROOT, "DEMO_MODE")) and not os.environ.get("TM_NO_DEMO")
DEMO_DIR = os.path.join(ROOT, "Demo")
_base = DEMO_DIR if DEMO else ROOT
# TM_* environment variables redirect folders to a test copy (see CLAUDE.md, "Rules to keep")
INBOX = os.environ.get("TM_INBOX") or os.path.join(ROOT, "Inbox")
PROCESSED = os.environ.get("TM_PROCESSED") or os.path.join(ROOT, "Processed")
OUTPUT = os.environ.get("TM_OUTPUT") or os.path.join(_base, "Output")
ARCHIVE = os.path.join(OUTPUT, "Archive")
LABELS = os.environ.get("TM_LABELS") or os.path.join(_base, "Labels")
LABEL_IMAGES = os.path.join(LABELS, "images")
SETTINGS = os.environ.get("TM_SETTINGS") or os.path.join(_base, "Settings")
REFERENCE = os.path.join(ROOT, "Reference")
DATA = os.environ.get("TM_DATA") or os.path.join(_base, "Data")      # history.db (pricing + chat)
REVIEW = os.environ.get("TM_REVIEW") or os.path.join(_base, "Review")
TRANSCRIPTS = os.path.join(PIPELINE, "pdin")          # pd_<scan>.py transcriptions (schema: pdin/CONVENTIONS.md)
NEW_TRANSCRIPTS = os.path.join(DEMO_DIR, "pdin") if DEMO else TRANSCRIPTS     # where the reading agent saves
WORK = os.path.join(_base if DEMO else PIPELINE, "_work")                    # scratch for builds / snippets

MAP_FILE = os.path.join(REFERENCE, "20250702_Thaimachio_Inventory_Map_Master_vF.xlsx")
PO_FILE = os.path.join(REFERENCE, "PO.xlsx")
COST69F_JSON = os.path.join(PIPELINE, "cost69f.json")
CURRENT_WORKBOOK = os.path.join(OUTPUT, "Thaimachio Cost Workbook.xlsx")
LABELS_DB = os.path.join(LABELS, "labels.db")
QUEUE_FILE = os.path.join(REVIEW, "queue.json")

if DEMO:                                               # first demo run: start from the committed (anonymised) state
    for name in ("Settings", "Data", "Output"):
        src, dst = os.path.join(ROOT, name), os.path.join(DEMO_DIR, name)
        if os.path.isdir(src) and not os.path.isdir(dst):
            shutil.copytree(src, dst, ignore=shutil.ignore_patterns("Archive", "*.tmp", "backtest.json"))

for _d in (INBOX, PROCESSED, OUTPUT, ARCHIVE, LABELS, LABEL_IMAGES, SETTINGS, REFERENCE, REVIEW, TRANSCRIPTS,
           NEW_TRANSCRIPTS, WORK, DATA):
    os.makedirs(_d, exist_ok=True)


def transcript_files():
    """All pd_*.py transcriptions (the committed ones plus, in demo mode, the ones read during demos)."""
    dirs = [TRANSCRIPTS] + ([NEW_TRANSCRIPTS] if NEW_TRANSCRIPTS != TRANSCRIPTS else [])
    return sorted(f for d in dirs for f in glob.glob(os.path.join(d, "pd_*.py")))


def find_scan(pdf_name):
    """Path of a scan by file name, looking in Inbox/ then Processed/."""
    for d in (INBOX, PROCESSED, os.path.join(ROOT, "Inbox"), os.path.join(ROOT, "Processed")):
        p = os.path.join(d, pdf_name)
        if os.path.exists(p):
            return p
    raise FileNotFoundError(f"{pdf_name} is in neither Inbox nor Processed")


def load_settings(name, default=None):
    path = os.path.join(SETTINGS, name + ".json")
    if not os.path.exists(path):
        return {} if default is None else default
    with io.open(path, encoding="utf-8-sig") as fh:
        return json.load(fh)


def save_settings(name, data):
    path = os.path.join(SETTINGS, name + ".json")
    tmp = path + ".tmp"
    with io.open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
    os.replace(tmp, path)
