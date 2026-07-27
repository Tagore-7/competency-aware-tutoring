import os, re, json, argparse, yaml
from data_loader import load_questions
from prompts import ASSESSMENT_CONDITIONS
from providers import call_model

RATING_RE = re.compile(r"rating\s*[:\-]?\s*(none|\d+)", re.I)

def parse(text):
    rating = None
    m = RATING_RE.search(text or "")
    if m and m.group(1).lower() != "none":
        try: rating = int(m.group(1))
        except ValueError: rating = None
    expl = ""
    em = re.search(r"explanation\s*[:\-]?\s*(.*)", text or "", re.I | re.S)
    if em: expl = em.group(1).strip()
    return rating, expl

def done_qids(path):
    if not os.path.exists(path): return set()
    seen = set()
    with open(path) as f:
        for line in f:
            try:
                r = json.loads(line)
                raw = str(r.get("raw") or "")
                if r.get("rating") is None and (raw.startswith("[ERROR]") or not raw.strip()):
                    continue
                seen.add(r["qid"])
            except Exception: pass
    return seen

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--models", nargs="*", help="subset of model names to run")
    ap.add_argument("--free-only", action="store_true")
    ap.add_argument("--tier", nargs="*", help="paid | local_small | local_large | optional")
    ap.add_argument("--limit", type=int, default=None, help="cap #questions (for a quick smoke test)")
    args = ap.parse_args()

    cfg = yaml.safe_load(open(args.config))
    conditions = cfg["settings"]["conditions"]
    outdir = cfg["settings"]["results_dir"]
    os.makedirs(outdir, exist_ok=True)

    models = cfg["models"]
    if args.models: models = [m for m in models if m["name"] in args.models]
    if args.free_only: models = [m for m in models if not m.get("paid")]
    if args.tier: models = [m for m in models if m.get("tier") in args.tier]

    missing = []
    for m in models:
        ke = m.get("key_env")
        if m["provider"] in ("anthropic", "openai", "deepseek") and ke and ke not in os.environ:
            missing.append(f"{m['name']} needs ${ke}")
    if missing:
        raise SystemExit("Missing API keys:\n  " + "\n  ".join(missing) +
                         "\n\nExport them in THIS shell, then re-run.")

    q = load_questions()
    if args.limit: q = q.head(args.limit)
    print(f"{len(q)} questions x {len(models)} models x {len(conditions)} conditions")

    for m in models:
        for cond in conditions:
            path = os.path.join(outdir, f"{m['name']}__{cond}.jsonl")
            already = done_qids(path)
            todo = q[~q["qid"].isin(already)]
            if len(todo) == 0:
                print(f"  {m['name']}/{cond}: complete, skipping")
                continue
            print(f"  {m['name']}/{cond}: {len(todo)} to do ({len(already)} cached)")
            n_todo = len(todo)
            with open(path, "a") as f:
                for i, (_, row) in enumerate(todo.iterrows(), 1):
                    prompt = ASSESSMENT_CONDITIONS[cond].format(question=row["question"])
                    try:
                        raw = call_model(m, prompt, max_tokens=cfg["settings"]["max_tokens"])
                        rating, expl = parse(raw)
                    except Exception as e:
                        raw, rating, expl = f"[ERROR] {e}", None, ""
                    f.write(json.dumps({
                        "qid": int(row["qid"]), "model": m["name"], "condition": cond,
                        "rating": rating, "explanation": expl, "raw": raw,
                    }) + "\n")
                    f.flush()
                    if i % 5 == 0 or i == n_todo:
                        print(f"    {m['name']}/{cond}: {i}/{n_todo}", flush=True)
    print("done.")

if __name__ == "__main__":
    main()
