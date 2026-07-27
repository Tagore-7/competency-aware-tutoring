# Competency-Aware LLM Tutoring for Digital Newcomers

Code and anonymized data for the paper *Meeting Learners Where They Are:
Competency-Aware LLM Tutoring for Digital Newcomers*.

This repository is released for anonymous peer review. It contains the full
experimental harness and the anonymized data used in the paper.

## What is here

**Code**
- `run_assessment.py` — rate every question with every model, both prompt conditions (resumable)
- `term_dropping.py` — the 12 matched jargon pairs and the probe experiment
- `run_dialogues.py` — generate baseline vs competency-aware tutoring dialogues
- `dialogue_analysis.py` — compare the two dialogue conditions (jargon, reading level, turns)
- `analyze.py` — all agreement metrics, tables, and figures
- `providers.py` — unified call layer (Anthropic / OpenAI / DeepSeek / local Ollama)
- `prompts.py` — exact prompts used, including both rating conditions
- `config.yaml` — model list and run settings
- `smoke_test.py`, `diagnose.py`, `finalize.py` — validation and cleanup utilities
- `run_all.sh`, `status.sh`, `setup.sh` — end-to-end runner and helpers

**Data** (`data/`, all anonymized)
- `question_competency_annotations_anonymized.xlsx` — 130 questions with two tutors' ratings and consensus
- `persona_ratings_anonymized.xlsx` — 10 learner personas rated by three raters
- `tutoring_dialogues_anonymized.xlsx` — baseline vs competency-aware dialogues per persona
- `library_problems.csv` — real problems used to ground the dialogues and probes

## Quick start

```bash
pip install -r requirements.txt
export DATA_DIR=./data

# verify the pipeline for free
python run_assessment.py --models mock
python analyze.py

# real runs (set API keys first for paid models; run Ollama for local models)
export ANTHROPIC_API_KEY=...  OPENAI_API_KEY=...  DEEPSEEK_API_KEY=...
python run_assessment.py --tier paid
python term_dropping.py --tier paid
python analyze.py
```

Every runner checkpoints, so an interrupted run resumes by re-issuing the command.

## Data notes

The questions come from a public help forum and were filtered for toxic content
and stripped of emails, links, and phone numbers. Rater identities are replaced
with neutral labels. Personas are constructed profiles, not real individuals.

## License

Data and code are released under CC BY 4.0. See LICENSE.
