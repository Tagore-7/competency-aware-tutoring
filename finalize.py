import os, json, glob, shutil, argparse
from collections import defaultdict

RES = "results"
BACKUP = "results_raw"


def quality(row):
    raw = str(row.get("raw") or "")
    if raw.startswith("[ERROR]"):
        return 0
    if not raw.strip():
        return 0
    if row.get("rating") is not None:
        return 3
    return 2


def key_for(row, kind):
    if kind == "assessment":
        return (row.get("model"), row.get("condition"), row.get("qid"))
    if kind == "termdrop":
        return (row.get("model"), row.get("condition"),
                row.get("pair_id"), row.get("variant"))
    return (row.get("model"), row.get("name"), row.get("condition"))


def kind_of(path):
    b = os.path.basename(path)
    if b.startswith("dialogues__"):
        return "dialogue"
    if b == "term_dropping.jsonl":
        return "termdrop"
    return "assessment"


def process(clean=False):
    files = sorted(glob.glob(os.path.join(RES, "*.jsonl")))
    if not files:
        print("no results found")
        return

    if clean and not os.path.exists(BACKUP):
        shutil.copytree(RES, BACKUP)
        print(f"backed up originals -> {BACKUP}/\n")

    summary = defaultdict(lambda: dict(kept=0, dropped=0, rated=0, none=0, bad=0))

    for path in files:
        kind = kind_of(path)
        best = {}
        order = []
        total = 0
        with open(path) as f:
            for line in f:
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                total += 1
                k = key_for(r, kind)
                if k not in best:
                    order.append(k)
                    best[k] = r
                elif quality(r) > quality(best[k]):
                    best[k] = r

        rows = [best[k] for k in order]
        label = os.path.basename(path).replace(".jsonl", "")
        s = summary[label]
        s["kept"] = len(rows)
        s["dropped"] = total - len(rows)
        for r in rows:
            q = quality(r)
            if q == 3:
                s["rated"] += 1
            elif q == 2:
                s["none"] += 1
            else:
                s["bad"] += 1

        if clean:
            with open(path, "w") as f:
                for r in rows:
                    f.write(json.dumps(r) + "\n")

    hdr = f"{'file':<40}{'rows':>6}{'dupes':>7}{'rated':>7}{'none':>6}{'bad':>6}"
    print(hdr)
    print("-" * len(hdr))
    for label in sorted(summary):
        s = summary[label]
        print(f"{label:<40}{s['kept']:>6}{s['dropped']:>7}{s['rated']:>7}"
              f"{s['none']:>6}{s['bad']:>6}")

    print("\nrated = usable numeric rating | none = model said 'not relevant' "
          "| bad = empty or error")
    if clean:
        print("\nCleaned. Now run:  python analyze.py")
    else:
        dupes = sum(s["dropped"] for s in summary.values())
        print(f"\n{dupes} duplicate rows would be removed. Run with --clean to do it.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--clean", action="store_true")
    process(ap.parse_args().clean)
