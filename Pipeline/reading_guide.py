"""Print what the labels database has learned, for the agents that read new scans:
the digit/letter confusions the user corrected, accuracy so far, and example crops (image path, true value, first reading).
Also lists the Inbox scans that still need reading.  Usage: python -I reading_guide.py"""
import sys, io, os, glob
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config, labels


def main():
    st = labels.stats()
    print(f"Labels: {st.get('labels', 0)} | first reading right: "
          f"{round(100 * st['accuracy']) if st.get('accuracy') is not None else '—'}%")
    conf = labels.confusions()
    print("\nConfusions corrected before (read → true, count):")
    print("  " + (", ".join(f"{c} ×{n}" for c, n in conf[:25]) if conf else "none yet"))
    print("\nExample crops of handwritten stack weights where the first reading was WRONG (open the image to compare):")
    wrong = [e for e in labels.examples(n=60) if not e["correct"]][:10]
    for e in wrong:
        print(f"  read {e['read']} → true {e['true']}   {os.path.normpath(e['image'])}")
    if not wrong:
        print("  none yet")
    print("\nExamples read correctly:")
    for e in [e for e in labels.examples(n=60) if e["correct"]][:5]:
        print(f"  {e['true']}   {os.path.normpath(e['image'])}")
    done = {os.path.basename(f)[3:-3] for f in glob.glob(os.path.join(config.TRANSCRIPTS, "pd_*.py"))}
    todo = [os.path.basename(f) for f in sorted(glob.glob(os.path.join(config.INBOX, "*.pdf")))
            if os.path.basename(f)[:-4] not in done]
    print(f"\nInbox scans still to read ({len(todo)}): " + (", ".join(todo) if todo else "none"))


if __name__ == "__main__":
    main()
