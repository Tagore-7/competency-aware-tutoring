import os, sys, time, argparse, yaml
from data_loader import load_questions
from prompts import ASSESSMENT_CONDITIONS
from providers import call_model
from run_assessment import parse

GREEN, RED, YELLOW, DIM, RESET = "\033[92m", "\033[91m", "\033[93m", "\033[2m", "\033[0m"


def check_model(m, questions, conditions, verbose):
    ok = empty = err = 0
    first_error = ""
    sample = ""
    times = []
    for cond in conditions:
        for q in questions:
            prompt = ASSESSMENT_CONDITIONS[cond].format(question=q)
            t0 = time.time()
            try:
                raw = call_model(m, prompt, retries=1)
                times.append(time.time() - t0)
                if not str(raw).strip():
                    empty += 1
                    if not first_error:
                        first_error = "empty response"
                    continue
                rating, _ = parse(raw)
                if rating is None:
                    if "none" in str(raw).lower()[:40]:
                        ok += 1
                    else:
                        empty += 1
                        if not first_error:
                            first_error = "no rating parsed"
                            sample = str(raw)[:200]
                else:
                    ok += 1
                    if not sample:
                        sample = str(raw)[:120].replace("\n", " | ")
            except Exception as e:
                times.append(time.time() - t0)
                err += 1
                if not first_error:
                    first_error = str(e)[:400]

    total = ok + empty + err
    if ok == total:
        status = "PASS"
    elif ok > 0:
        status = "PARTIAL"
    else:
        status = "FAIL"
    detail = f"ok={ok} empty/unparsed={empty} error={err}"
    return status, detail, first_error, sample, times


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--models", nargs="*")
    ap.add_argument("--tier", nargs="*")
    ap.add_argument("-n", "--n-questions", type=int, default=2)
    ap.add_argument("--verbose", action="store_true")
    a = ap.parse_args()

    cfg = yaml.safe_load(open(a.config))
    models = [m for m in cfg["models"] if m["name"] != "mock"]
    if a.models:
        models = [m for m in models if m["name"] in a.models]
    if a.tier:
        models = [m for m in models if m.get("tier") in a.tier]

    conditions = cfg["settings"]["conditions"]
    qs = load_questions()["question"].dropna().head(a.n_questions).tolist()

    n_calls = len(qs) * len(conditions)
    print(f"Smoke test: {len(models)} models x {n_calls} calls each\n")

    results = {}
    for m in models:
        label = f"{m['name']} ({m.get('tier','?')})"
        print(f"{DIM}testing {label} ...{RESET}", end=" ", flush=True)
        status, detail, err, sample, times = check_model(m, qs, conditions, a.verbose)
        results[m["name"]] = (status, m.get("tier"))
        color = {"PASS": GREEN, "PARTIAL": YELLOW, "FAIL": RED}[status]
        avg = f"{sum(times)/len(times):.1f}s/call" if times else "-"
        print(f"{color}{status}{RESET}  {detail}  {DIM}{avg}{RESET}")
        if status != "PASS" and err:
            print(f"    {RED}why:{RESET} {err}")
        if sample and (a.verbose or status == "PASS"):
            print(f"    {DIM}sample: {sample}{RESET}")

    print("\n" + "=" * 60)
    good = [n for n, (s, _) in results.items() if s == "PASS"]
    part = [n for n, (s, _) in results.items() if s == "PARTIAL"]
    bad = [n for n, (s, _) in results.items() if s == "FAIL"]

    if good:
        print(f"{GREEN}READY ({len(good)}):{RESET} " + ", ".join(good))
    if part:
        print(f"{YELLOW}FLAKY ({len(part)}):{RESET} " + ", ".join(part))
        print("       these will produce partial data; usable but check coverage after.")
    if bad:
        print(f"{RED}BROKEN ({len(bad)}):{RESET} " + ", ".join(bad))
        print("       fix these or drop them from config.yaml before the full run.")

    print()
    if bad:
        print("Do NOT start the full run yet. Fix or remove the broken models first.")
        sys.exit(1)
    elif part:
        print("Safe to run, but expect gaps from the flaky models.")
    else:
        print("All models healthy. Safe to run:  bash run_all.sh")


if __name__ == "__main__":
    main()
