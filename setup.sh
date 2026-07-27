#!/usr/bin/env bash
set -e

ENV_NAME=aaai27

echo "==> Creating conda env: $ENV_NAME"
if conda env list | grep -q "^$ENV_NAME "; then
  echo "    env already exists, reusing"
else
  conda create -y -n "$ENV_NAME" python=3.11
fi

echo "==> Installing requirements"
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate "$ENV_NAME"
pip install -r requirements.txt

echo "==> Checking data files"
MISSING=0
for f in question_competency_annotations_anonymized.xlsx \
         persona_ratings_anonymized.xlsx \
         learner_personas_anonymized.xlsx \
         tutoring_dialogues_anonymized.xlsx; do
  if [ ! -f "data/$f" ]; then
    echo "    MISSING: data/$f"
    MISSING=1
  fi
done
if [ "$MISSING" = "1" ]; then
  echo "    -> put the four anonymized xlsx files in ./data/ then re-run"
  exit 1
fi
echo "    all four data files present"

echo "==> Smoke test (free, no API calls)"
export DATA_DIR=./data
python run_assessment.py --models mock --limit 10
python analyze.py

echo
echo "==> Setup OK."
echo "    conda activate $ENV_NAME"
echo "    export DATA_DIR=./data"
echo "    then set your API keys and run the real tiers (see README)."
