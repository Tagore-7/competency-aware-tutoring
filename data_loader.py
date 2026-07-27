import os
import pandas as pd

DATA_DIR = os.environ.get("DATA_DIR", ".")

def _p(name): return os.path.join(DATA_DIR, name)

def load_questions():
    f = _p("question_competency_annotations_anonymized.xlsx")
    d30 = pd.read_excel(f, sheet_name="30_samples_dataset")
    d100 = pd.read_excel(f, sheet_name="100_samples_dataset")
    def norm(df, src):
        out = pd.DataFrame({
            "question": df["Question"],
            "human_a": df["Annotator_A_Score"],
            "human_b": df["Annotator_B_Score"],
            "human_consensus": df["Consensus_Score"],
            "expl_a": df.get("Annotator_A_Explanation"),
            "expl_b": df.get("Annotator_B_Explanation"),
            "source": src,
        })
        return out
    df = pd.concat([norm(d30, "set30"), norm(d100, "set100")], ignore_index=True)
    df = df[df["question"].notna()].reset_index(drop=True)
    df["qid"] = df.index
    return df

def load_persona_ratings():
    f = _p("persona_ratings_anonymized.xlsx")
    frames = []
    for rater in ["Rater_A", "Rater_B", "Rater_C"]:
        df = pd.read_excel(f, sheet_name=rater)
        df = df[df["Persona"].notna()]
        frames.append(pd.DataFrame({
            "persona": df["Persona"],
            "rater": rater,
            "competency": df["Competency (1 low - 7 high)"],
            "anxiety": df["Tech Anxiety (1 low - 7 high)"],
        }))
    long = pd.concat(frames, ignore_index=True)
    long["pid"] = long.groupby("persona", sort=False).ngroup()
    return long

def load_personas_with_problems():
    pf = _p("learner_personas_anonymized.xlsx")
    problems = []
    try:
        prob = pd.read_excel(pf, sheet_name="Problems", header=None)
        problems = [p for p in prob[0].tolist() if isinstance(p, str)]
    except Exception:
        pass
    df = pd.read_excel(_p("tutoring_dialogues_anonymized.xlsx"))
    personas = df[["Person_Name", "Persona"]].dropna().rename(
        columns={"Person_Name": "name", "Persona": "persona"})
    return personas.reset_index(drop=True), problems

if __name__ == "__main__":
    q = load_questions()
    print("questions:", len(q), "| columns:", list(q.columns))
    pr = load_persona_ratings()
    print("persona ratings (long):", len(pr), "| personas:", pr['pid'].nunique())
    per, probs = load_personas_with_problems()
    print("personas:", len(per), "| real problems:", len(probs))
