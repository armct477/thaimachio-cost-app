"""Labels database: every value the user confirmed, with the image crop it was read from.

Labels/labels.db (SQLite) + Labels/labels.csv (same rows, for Excel) + Labels/images/<id>.png.
Used (1) as few-shot examples per writer when reading new scans, (2) for digit-confusion warnings,
(3) to track reading accuracy over time."""
import csv, datetime, io, os, sqlite3
from collections import Counter
import config

COLS = ["id", "created", "pd", "source_pdf", "page", "cutting_order", "code", "field", "stack", "value_read",
        "value_true", "correct", "confidence", "writer", "image", "origin", "note"]


def connect():
    db = sqlite3.connect(config.LABELS_DB)
    db.execute("""CREATE TABLE IF NOT EXISTS labels (
        id INTEGER PRIMARY KEY AUTOINCREMENT, created TEXT, pd TEXT, source_pdf TEXT, page INTEGER,
        cutting_order TEXT, code TEXT, field TEXT, stack INTEGER, value_read TEXT, value_true TEXT,
        correct INTEGER, confidence REAL, writer TEXT, image TEXT, origin TEXT, note TEXT,
        UNIQUE(pd, cutting_order, code, field, stack))""")
    return db


def _norm(v):
    if v is None:
        return None
    if isinstance(v, float):
        return f"{v:g}"
    return str(v).strip()


def add(pd, source_pdf, page, cutting_order, code, field, stack, value_read, value_true, confidence=None,
        writer=None, image=None, origin="review", note=""):
    """Insert or update one confirmed label. `image` is a PIL image (saved to Labels/images)."""
    db = connect()
    vr, vt = _norm(value_read), _norm(value_true)
    correct = None if vr is None else int(vr == vt)
    writer = writer or pd
    cur = db.execute("""INSERT INTO labels (created, pd, source_pdf, page, cutting_order, code, field, stack, value_read,
                        value_true, correct, confidence, writer, image, origin, note)
                        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                        ON CONFLICT(pd, cutting_order, code, field, stack) DO UPDATE SET
                        value_true=excluded.value_true, correct=excluded.correct, origin=excluded.origin,
                        note=excluded.note, created=excluded.created""",
                     (datetime.datetime.now().isoformat(timespec="seconds"), pd, source_pdf, page, cutting_order or "",
                      code or "", field, stack if stack is not None else -1, vr, vt, correct, confidence, writer,
                      None, origin, note))
    rid = cur.lastrowid or db.execute("""SELECT id FROM labels WHERE pd=? AND cutting_order=? AND code=? AND field=? AND stack=?""",
                                      (pd, cutting_order or "", code or "", field, stack if stack is not None else -1)).fetchone()[0]
    if image is not None:
        name = f"{rid:05d}.png"
        image.save(os.path.join(config.LABEL_IMAGES, name))
        db.execute("UPDATE labels SET image=? WHERE id=?", (f"images/{name}", rid))
    db.commit()
    db.close()
    return rid


def export_csv():
    db = connect()
    rows = db.execute(f"SELECT {', '.join(COLS)} FROM labels ORDER BY id").fetchall()
    db.close()
    with io.open(os.path.join(config.LABELS, "labels.csv"), "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(COLS)
        w.writerows(rows)
    return len(rows)


def stats():
    db = connect()
    total, read, right = db.execute("SELECT COUNT(*), COUNT(correct), SUM(correct) FROM labels").fetchone()
    by_field = db.execute("SELECT field, COUNT(correct), SUM(correct) FROM labels WHERE correct IS NOT NULL GROUP BY field").fetchall()
    db.close()
    return {"labels": total, "with_first_reading": read, "first_reading_correct": right or 0,
            "accuracy": round((right or 0) / read, 3) if read else None,
            "by_field": {f: {"n": n, "correct": c or 0} for f, n, c in by_field}}


def confusions(writer=None, min_count=1):
    """Digit substitutions seen (read → true), from same-length numeric readings."""
    db = connect()
    q = "SELECT value_read, value_true FROM labels WHERE correct = 0" + (" AND writer = ?" if writer else "")
    rows = db.execute(q, (writer,) if writer else ()).fetchall()
    db.close()
    c = Counter()
    for vr, vt in rows:
        if vr and vt and len(vr) == len(vt):
            for a, b in zip(vr, vt):
                if a != b:
                    c[(a, b)] += 1
    return [(f"{a}→{b}", n) for (a, b), n in c.most_common() if n >= min_count]


def examples(writer=None, field_like="Stack", n=12):
    """Recent confirmed crops (image path, true value) to show as reading examples."""
    db = connect()
    q = "SELECT image, value_true, value_read, correct FROM labels WHERE image IS NOT NULL AND field LIKE ?"
    args = [field_like + "%"]
    if writer:
        q += " AND writer = ?"
        args.append(writer)
    q += " ORDER BY correct ASC, id DESC LIMIT ?"
    args.append(n)
    rows = db.execute(q, args).fetchall()
    db.close()
    return [{"image": os.path.join(config.LABELS, r[0]), "true": r[1], "read": r[2], "correct": r[3]} for r in rows]
