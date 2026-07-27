import os, json, glob, warnings, yaml
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
from sklearn.metrics import cohen_kappa_score
from scipy.stats import pearsonr
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from data_loader import load_questions, load_persona_ratings

cfg = yaml.safe_load(open("config.yaml"))
RES = cfg["settings"]["results_dir"]
OUT = cfg["settings"]["analysis_dir"]
os.makedirs(OUT, exist_ok=True)

def kappas(a, b):
    a, b = np.array(a), np.array(b)
    return (cohen_kappa_score(a, b),
            cohen_kappa_score(a, b, weights="quadratic"),
            pearsonr(a, b)[0])

def load_results():
    rows = []
    for path in glob.glob(os.path.join(RES, "*__*.jsonl")):
        if os.path.basename(path).startswith("dialogues__"):
            continue
        with open(path) as f:
            for line in f:
                try: rows.append(json.loads(line))
                except Exception: pass
    return pd.DataFrame(rows)


def human_distributions(q):
    rows = []
    for col, label in [("human_a", "Annotator A"), ("human_b", "Annotator B"),
                       ("human_consensus", "Consensus")]:
        s = q[col].dropna()
        counts = s.value_counts().reindex([1, 2, 3, 4, 5], fill_value=0)
        r = {"rater": label, "n": len(s), "mean": s.mean(), "sd": s.std()}
        for k in [1, 2, 3, 4, 5]:
            r[f"n_{k}"] = int(counts[k])
            r[f"pct_{k}"] = 100 * counts[k] / len(s)
        rows.append(r)
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(OUT, "human_rating_distribution.csv"), index=False)

    d = q.dropna(subset=["human_a", "human_b"])
    diff = d["human_a"] - d["human_b"]
    dis = pd.DataFrame([{
        "n": len(d),
        "exact_agreement_pct": 100 * (diff == 0).mean(),
        "within_1_pt_pct": 100 * (diff.abs() <= 1).mean(),
        "max_abs_diff": int(diff.abs().max()),
    }])
    dis.to_csv(os.path.join(OUT, "human_disagreement.csv"), index=False)

    fig, axes = plt.subplots(1, 4, figsize=(13, 3))
    for ax, (col, label) in zip(axes[:3], [("human_a", "Annotator A"),
                                           ("human_b", "Annotator B"),
                                           ("human_consensus", "Consensus")]):
        ax.hist(q[col].dropna(), bins=[0.5,1.5,2.5,3.5,4.5,5.5], rwidth=0.9)
        ax.set_title(label, fontsize=9); ax.set_xticks([1,2,3,4,5])
        ax.set_xlabel("competency rating"); ax.set_ylabel("count")
    axes[3].hist(diff, bins=np.arange(-2.5, 3.5, 1), rwidth=0.9, color="gray")
    axes[3].set_title("A - B difference", fontsize=9); axes[3].set_xlabel("difference")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig_human_ratings.png"), dpi=130)
    plt.close(fig)
    return df, dis


def human_reliability(q):
    out = []
    for src, g in q.groupby("source"):
        g = g.dropna(subset=["human_a", "human_b"])
        k, kq, p = kappas(g["human_a"], g["human_b"])
        out.append({"set": src, "n": len(g), "pearson": p,
                    "kappa_unweighted": k, "kappa_quadratic": kq})
    df = pd.DataFrame(out)
    df.to_csv(os.path.join(OUT, "human_reliability.csv"), index=False)
    return df


def persona_reliability(long):
    out = []
    for dim in ["competency", "anxiety"]:
        wide = long.pivot_table(index="pid", columns="rater", values=dim)
        raters = list(wide.columns)
        pair = [pearsonr(wide[i], wide[j])[0]
                for a, i in enumerate(raters) for j in raters[a+1:]]
        out.append({"dimension": dim, "n_personas": len(wide),
                    "mean_pairwise_pearson": np.mean(pair),
                    "mean_per_item_sd": wide.std(axis=1, ddof=1).mean()})
    df = pd.DataFrame(out)
    df.to_csv(os.path.join(OUT, "persona_reliability.csv"), index=False)
    return df


def model_analyses(res, q):
    if res.empty:
        print("  (no model results yet -- run run_assessment.py first)")
        return
    human = q.set_index("qid")["human_consensus"]

    stats = []
    for (mdl, cond), g in res.groupby(["model", "condition"]):
        r = g["rating"]
        stats.append({"model": mdl, "condition": cond, "n": len(g),
                      "pct_none": r.isna().mean(),
                      "mean": r.dropna().mean(), "std": r.dropna().std()})
    pd.DataFrame(stats).to_csv(os.path.join(OUT, "model_score_stats.csv"), index=False)

    mvh = []
    for mdl, g in res.groupby("model"):
        for cond in g["condition"].unique():
            gc = g[g["condition"] == cond].dropna(subset=["rating"]).set_index("qid")
            common = gc.index.intersection(human.dropna().index)
            if len(common) < 5: continue
            a = gc.loc[common, "rating"].astype(int)
            b = human.loc[common].astype(int)
            k, kq, p = kappas(a, b)
            mvh.append({"model": mdl, "condition": cond, "n": len(common),
                        "pearson_vs_human": p, "kappa_unw": k, "kappa_quad": kq})
    pd.DataFrame(mvh).to_csv(os.path.join(OUT, "model_vs_human.csv"), index=False)

    effect = []
    for mdl, g in res.groupby("model"):
        piv = g.pivot_table(index="qid", columns="condition", values="rating")
        if {"plain", "digcomp"}.issubset(piv.columns):
            pv = piv.dropna(subset=["plain", "digcomp"])
            if len(pv) >= 5:
                k, kq, p = kappas(pv["plain"].astype(int), pv["digcomp"].astype(int))
                row = {"model": mdl, "n": len(pv), "pearson_plain_vs_digcomp": p,
                       "kappa_quad": kq}
                sim = explanation_similarity(g)
                row.update(sim)
                effect.append(row)
    if effect:
        pd.DataFrame(effect).to_csv(os.path.join(OUT, "digcomp_effect.csv"), index=False)

    intermodel_agreement(res)

    make_figures(res)

def explanation_similarity(g):
    try:
        piv = g.pivot_table(index="qid", columns="condition", values="explanation",
                            aggfunc="first")
        if not {"plain", "digcomp"}.issubset(piv.columns): return {}
        piv = piv.dropna(subset=["plain", "digcomp"])
        cand = piv["digcomp"].astype(str).tolist()
        ref = piv["plain"].astype(str).tolist()
        res = {}
        try:
            from rouge_score import rouge_scorer
            sc = rouge_scorer.RougeScorer(["rougeL"], use_stemmer=True)
            res["rougeL"] = np.mean([sc.score(r, c)["rougeL"].fmeasure
                                     for r, c in zip(ref, cand)])
        except Exception: pass
        try:
            from bert_score import score as bscore
            _, _, F1 = bscore(cand, ref, lang="en", verbose=False)
            res["bertscore_f1"] = float(F1.mean())
        except Exception: pass
        return res
    except Exception:
        return {}

def intermodel_agreement(res):
    cond = "digcomp" if (res["condition"] == "digcomp").any() else "plain"
    sub = res[res["condition"] == cond].dropna(subset=["rating"])
    piv = sub.pivot_table(index="qid", columns="model", values="rating")
    models = list(piv.columns)
    mat = pd.DataFrame(index=models, columns=models, dtype=float)
    for i in models:
        for j in models:
            if i == j:
                mat.loc[i, j] = 1.0
                continue
            d = piv[[i, j]].dropna()
            if len(d) >= 5:
                mat.loc[i, j] = cohen_kappa_score(d.iloc[:, 0].astype(int),
                                                  d.iloc[:, 1].astype(int),
                                                  weights="quadratic")
    mat.to_csv(os.path.join(OUT, "intermodel_agreement.csv"))

def make_figures(res):
    for cond in res["condition"].unique():
        sub = res[res["condition"] == cond].dropna(subset=["rating"])
        models = sorted(sub["model"].unique())
        if not models: continue
        fig, axes = plt.subplots(1, len(models), figsize=(3*len(models), 3), squeeze=False)
        for ax, mdl in zip(axes[0], models):
            ax.hist(sub[sub["model"] == mdl]["rating"], bins=[0.5,1.5,2.5,3.5,4.5,5.5],
                    rwidth=0.9)
            ax.set_title(mdl, fontsize=8); ax.set_xlabel("score"); ax.set_xticks([1,2,3,4,5])
        fig.suptitle(f"Score distribution ({cond})")
        fig.tight_layout()
        fig.savefig(os.path.join(OUT, f"fig_scores_{cond}.png"), dpi=130)
        plt.close(fig)

def to_latex(dfs):
    with open(os.path.join(OUT, "tables.tex"), "w") as f:
        for name, df in dfs.items():
            if df is None or (hasattr(df, "empty") and df.empty): continue
            f.write(f"% ==== {name} ====\n")
            f.write(df.round(4).to_latex(index=False))
            f.write("\n\n")

def main():
    q = load_questions()
    hr = human_reliability(q)
    print("Human reliability:\n", hr.to_string(index=False))
    hd, hdis = human_distributions(q)
    print("\nHuman rating distribution:\n", hd.to_string(index=False))
    print("\nHuman disagreement:\n", hdis.to_string(index=False))
    pr = persona_reliability(load_persona_ratings())
    print("\nPersona reliability:\n", pr.to_string(index=False))
    res = load_results()
    model_analyses(res, q)
    dfs = {"human_reliability": hr, "human_rating_distribution": hd,
           "human_disagreement": hdis, "persona_reliability": pr}
    for csv in ["model_score_stats", "model_vs_human", "digcomp_effect"]:
        p = os.path.join(OUT, csv + ".csv")
        if os.path.exists(p): dfs[csv] = pd.read_csv(p)
    to_latex(dfs)
    print(f"\nWrote tables + figures to {OUT}/")

if __name__ == "__main__":
    main()
