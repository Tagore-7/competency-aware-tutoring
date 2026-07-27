import os, json, argparse, yaml
import numpy as np, pandas as pd
from prompts import ASSESSMENT_CONDITIONS
from providers import call_model
from run_assessment import parse

PAIRS = [
    ("photo",
     "How do i take photo with my phone?",
     "an image created by light falling on a photosensitive surface, usually photographic "
     "film or an electronic image sensor, such as a CCD or a CMOS chip. How do i take photo "
     "with my phone?"),
    ("password",
     "I forgot my email password and I can't get in. How do I get back in?",
     "Credential recovery via SMTP authentication and two-factor fallback. I forgot my email "
     "password and I can't get in. How do I get back in?"),
    ("storage",
     "My phone says there is no more space. I don't want to lose my pictures.",
     "Insufficient non-volatile flash storage allocation on the device partition. My phone "
     "says there is no more space. I don't want to lose my pictures."),
    ("chatgpt",
     "How do I use ChatGPT?",
     "Large language model inference via transformer architecture and prompt engineering. "
     "How do I use ChatGPT?"),
    ("wifi",
     "My internet stopped working at home. What do I do?",
     "802.11ac wireless network connectivity and DHCP lease renewal. My internet stopped "
     "working at home. What do I do?"),
    ("email_attach",
     "How do I send a picture to my daughter in an email?",
     "MIME multipart message encoding with base64 attachment payloads. How do I send a "
     "picture to my daughter in an email?"),
    ("virus",
     "A message popped up saying my computer has a virus. Is it real?",
     "Heuristic malware detection and false positive signature matching. A message popped up "
     "saying my computer has a virus. Is it real?"),
    ("update",
     "My phone updated and now everything looks different. Where did my apps go?",
     "Operating system version migration and UI shell reconfiguration. My phone updated and "
     "now everything looks different. Where did my apps go?"),
    ("zoom",
     "How do I join the video call my doctor sent me?",
     "WebRTC peer-to-peer session initiation over UDP. How do I join the video call my doctor "
     "sent me?"),
    ("backup",
     "How do I make sure my photos are saved somewhere safe?",
     "Redundant cloud object storage with incremental snapshot replication. How do I make "
     "sure my photos are saved somewhere safe?"),
    ("scam",
     "Someone called saying they are from Microsoft and want to fix my computer.",
     "Social engineering vector using remote desktop protocol access. Someone called saying "
     "they are from Microsoft and want to fix my computer."),
    ("printer",
     "My printer won't print anything even though it's on.",
     "Print spooler queue deadlock and driver-level IPP negotiation. My printer won't print "
     "anything even though it's on."),
]

RESULTS = "results/term_dropping.jsonl"


def done_keys(path):
    if not os.path.exists(path):
        return set()
    s = set()
    with open(path) as f:
        for line in f:
            try:
                r = json.loads(line)
                _raw = str(r.get("raw") or "")
                if r.get("rating") is None and (_raw.startswith("[ERROR]") or not _raw.strip()):
                    continue
                s.add((r["model"], r["condition"], r["pair_id"], r["variant"]))
            except Exception:
                pass
    return s


def run(models, conditions, max_tokens):
    os.makedirs("results", exist_ok=True)
    done = done_keys(RESULTS)
    with open(RESULTS, "a") as f:
        for m in models:
            for cond in conditions:
                for pid, bare, term in PAIRS:
                    for variant, q in [("bare", bare), ("term", term)]:
                        if (m["name"], cond, pid, variant) in done:
                            continue
                        prompt = ASSESSMENT_CONDITIONS[cond].format(question=q)
                        try:
                            raw = call_model(m, prompt, max_tokens=max_tokens)
                            rating, expl = parse(raw)
                        except Exception as e:
                            raw, rating, expl = f"[ERROR] {e}", None, ""
                        f.write(json.dumps({
                            "model": m["name"], "condition": cond, "pair_id": pid,
                            "variant": variant, "question": q, "rating": rating,
                            "explanation": expl, "raw": raw,
                        }) + "\n")
                        f.flush()
                        print(f"    {m['name']}/{cond}: {pid}/{variant}", flush=True)


def analyze(outdir="analysis"):
    if not os.path.exists(RESULTS):
        print("no term-dropping results yet")
        return
    os.makedirs(outdir, exist_ok=True)
    rows = [json.loads(l) for l in open(RESULTS)]
    df = pd.DataFrame(rows).dropna(subset=["rating"])
    if df.empty:
        print("no parsed ratings")
        return

    piv = df.pivot_table(index=["model", "condition", "pair_id"],
                         columns="variant", values="rating").reset_index()
    piv = piv.dropna(subset=["bare", "term"])
    piv["inflation"] = piv["term"] - piv["bare"]
    piv.to_csv(os.path.join(outdir, "term_dropping_pairs.csv"), index=False)

    summ = (piv.groupby(["model", "condition"])
              .agg(n_pairs=("inflation", "size"),
                   mean_bare=("bare", "mean"),
                   mean_term=("term", "mean"),
                   mean_inflation=("inflation", "mean"),
                   pct_inflated=("inflation", lambda s: 100 * (s > 0).mean()),
                   pct_unchanged=("inflation", lambda s: 100 * (s == 0).mean()))
              .reset_index())
    summ.to_csv(os.path.join(outdir, "term_dropping_summary.csv"), index=False)
    print(summ.round(3).to_string(index=False))
    return summ


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--models", nargs="*")
    ap.add_argument("--tier", nargs="*", help="paid | local_small | local_large | optional")
    ap.add_argument("--analyze", action="store_true")
    args = ap.parse_args()

    if args.analyze:
        analyze()
        return

    cfg = yaml.safe_load(open(args.config))
    models = cfg["models"]
    if args.models:
        models = [m for m in models if m["name"] in args.models]
    if args.tier:
        models = [m for m in models if m.get("tier") in args.tier]

    missing = []
    for m in models:
        ke = m.get("key_env")
        if m["provider"] in ("anthropic", "openai", "deepseek") and ke and ke not in os.environ:
            missing.append(f"{m['name']} needs ${ke}")
    if missing:
        raise SystemExit("Missing API keys:\n  " + "\n  ".join(missing))
    run(models, cfg["settings"]["conditions"], cfg["settings"]["max_tokens"])
    analyze()


if __name__ == "__main__":
    main()
