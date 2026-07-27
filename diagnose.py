import os, re, json, glob, argparse
from collections import defaultdict

RES = "results"

OLD_RATING_RE = re.compile(r"rating\s*[:\-]?\s*(none|\d+)", re.I)

THINK_RE = re.compile(r"<think>.*?</think>", re.I | re.S)
OPEN_THINK_RE = re.compile(r"<think>.*$", re.I | re.S)

def parse_improved(text):
    if not text:
        return None, "", "empty"
    t = text

    truncated_think = bool(OPEN_THINK_RE.search(THINK_RE.sub("", t)))
    t = THINK_RE.sub("", t)
    t = OPEN_THINK_RE.sub("", t)

    clean = t.replace("*", "").replace("#", "").replace("`", "")

    m = re.search(r"rating\s*[:\-]?\s*\n?\s*(none|n/?a|\d+)\s*(?:/\s*5)?", clean, re.I)
    if m:
        v = m.group(1).lower()
        if v.startswith("n"):
            return None, clean.strip(), "explicit_none"
        return int(v), _explanation(clean), "ok"

    m = re.search(r"^\s*([1-5])\s*(?:/\s*5)?\s*$", clean, re.M)
    if m:
        return int(m.group(1)), _explanation(clean), "loose_line"

    m = re.search(r"(?:rate|score|assess)[^\.\n]{0,40}?\b([1-5])\b", clean, re.I)
    if m:
        return int(m.group(1)), _explanation(clean), "loose_phrase"

    if truncated_think or len(text) > 400:
        return None, clean.strip(), "truncated_or_no_rating"
    return None, clean.strip(), "unparseable"

def _explanation(clean):
    m = re.search(r"explanation\s*[:\-]?\s*(.*)", clean, re.I | re.S)
    return m.group(1).strip() if m else clean.strip()

def iter_files():
    for p in sorted(glob.glob(os.path.join(RES, "*.jsonl"))):
        if os.path.basename(p).startswith("dialogues__"):
            continue
        yield p

def report(n_samples=0, repair=False):
    stats = defaultdict(lambda: dict(total=0, had=0, recovered=0, still=0,
                                     err=0, valid_none=0, reasons=defaultdict(int)))
    samples = defaultdict(list)

    for path in iter_files():
        rows = []
        changed = False
        with open(path) as f:
            for line in f:
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                key = f"{r.get('model')}/{r.get('condition')}"
                s = stats[key]
                s["total"] += 1
                raw = r.get("raw") or ""

                if str(raw).startswith("[ERROR]"):
                    s["err"] += 1
                    rows.append(r)
                    continue

                if r.get("rating") is not None:
                    s["had"] += 1
                else:
                    new_rating, new_expl, reason = parse_improved(raw)
                    s["reasons"][reason] += 1
                    if reason == "explicit_none":
                        s["valid_none"] = s.get("valid_none", 0) + 1
                    elif new_rating is not None:
                        s["recovered"] += 1
                        if repair:
                            r["rating"] = new_rating
                            r["explanation"] = new_expl or r.get("explanation", "")
                            r["repaired"] = True
                            changed = True
                    elif reason != "explicit_none":
                        s["still"] += 1
                        if len(samples[key]) < n_samples:
                            samples[key].append((reason, str(raw)[:300]))
                rows.append(r)

        if repair and changed:
            with open(path, "w") as f:
                for r in rows:
                    f.write(json.dumps(r) + "\n")

    hdr = f"{'model/condition':<34}{'total':>6}{'ok':>6}{'recov':>7}{'none':>6}{'lost':>6}{'err':>5}"
    print(hdr)
    print("-" * len(hdr))
    for key in sorted(stats):
        s = stats[key]
        print(f"{key:<34}{s['total']:>6}{s['had']:>6}{s['recovered']:>7}"
              f"{s.get('valid_none',0):>6}{s['still']:>6}{s['err']:>5}")

    print("\nfailure reasons:")
    for key in sorted(stats):
        if stats[key]["reasons"]:
            rs = ", ".join(f"{k}={v}" for k, v in sorted(stats[key]["reasons"].items()))
            print(f"  {key:<34} {rs}")

    if n_samples:
        print("\nsample unrecovered outputs:")
        for key, items in samples.items():
            print(f"\n--- {key} ---")
            for reason, txt in items:
                print(f"  [{reason}] {txt!r}")

    if repair:
        tot = sum(s["recovered"] for s in stats.values())
        print(f"\nREPAIRED {tot} rows in place. Re-run: python analyze.py")
    else:
        tot = sum(s["recovered"] for s in stats.values())
        lost = sum(s["still"] for s in stats.values())
        print(f"\n{tot} rows are recoverable by re-parsing (run with --repair).")
        print(f"{lost} rows cannot be recovered and need a re-run with higher max_tokens.")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", type=int, default=0)
    ap.add_argument("--repair", action="store_true")
    a = ap.parse_args()
    report(a.samples, a.repair)
