import os, json, argparse, yaml
from data_loader import load_personas_with_problems
from prompts import DIALOGUE_CONDITIONS
from providers import call_model

def done_keys(path):
    if not os.path.exists(path): return set()
    s = set()
    with open(path) as f:
        for line in f:
            try:
                r = json.loads(line); s.add((r["name"], r["condition"]))
            except Exception: pass
    return s

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--models", nargs="*")
    ap.add_argument("--problem", default=None, help="override; default = first real logged problem")
    args = ap.parse_args()

    cfg = yaml.safe_load(open(args.config))
    outdir = cfg["settings"]["results_dir"]; os.makedirs(outdir, exist_ok=True)
    models = cfg["models"]
    if args.models: models = [m for m in models if m["name"] in args.models]

    personas, problems = load_personas_with_problems()
    problem = args.problem or (problems[0] if problems else "a technology problem they are facing")

    for m in models:
        path = os.path.join(outdir, f"dialogues__{m['name']}.jsonl")
        done = done_keys(path)
        with open(path, "a") as f:
            for _, row in personas.iterrows():
                for cond, tmpl in DIALOGUE_CONDITIONS.items():
                    if (row["name"], cond) in done: continue
                    prompt = tmpl.format(name=row["name"], persona=row["persona"], problem=problem)
                    try:
                        text = call_model(m, prompt, max_tokens=1200)
                    except Exception as e:
                        text = f"[ERROR] {e}"
                    f.write(json.dumps({"name": row["name"], "condition": cond,
                                        "model": m["name"], "problem": problem,
                                        "dialogue": text}) + "\n")
                    f.flush()
    print("done.")

if __name__ == "__main__":
    main()
