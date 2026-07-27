#!/usr/bin/env bash

set -u
export DATA_DIR="${DATA_DIR:-./data}"

LOG_DIR="logs"
mkdir -p "$LOG_DIR" results analysis
MAIN_LOG="$LOG_DIR/run_all.log"

log() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*" | tee -a "$MAIN_LOG"; }

stage() {
  local name="$1"; shift
  local stage_log="$LOG_DIR/${name}.log"
  log "START  $name"
  local t0=$SECONDS
  set -o pipefail
  if "$@" 2>&1 | tee -a "$stage_log"; then
    log "OK     $name  ($((SECONDS - t0))s)  -> $stage_log"
  else
    log "FAILED $name  ($((SECONDS - t0))s)  -> see $stage_log (continuing)"
  fi
}

log "================ run_all.sh starting ================"
log "DATA_DIR=$DATA_DIR"

missing_data=0
for f in question_competency_annotations_anonymized.xlsx \
         persona_ratings_anonymized.xlsx \
         learner_personas_anonymized.xlsx \
         tutoring_dialogues_anonymized.xlsx; do
  [ -f "$DATA_DIR/$f" ] || { log "MISSING DATA: $DATA_DIR/$f"; missing_data=1; }
done
if [ "$missing_data" = "1" ]; then
  log "ABORT: put the four anonymized xlsx files in $DATA_DIR and re-run."
  exit 1
fi

PAID_OK=1
for k in ANTHROPIC_API_KEY OPENAI_API_KEY DEEPSEEK_API_KEY; do
  if [ -z "${!k:-}" ]; then
    log "NOTE: \$$k not set -> paid tier will be SKIPPED"
    PAID_OK=0
  fi
done

OLLAMA_OK=0
if command -v ollama >/dev/null 2>&1; then
  if curl -sf http://localhost:11434/api/tags >/dev/null 2>&1; then
    OLLAMA_OK=1
    log "ollama is running"
  else
    log "ollama installed but not serving; starting it in the background"
    nohup ollama serve >> "$LOG_DIR/ollama.log" 2>&1 &
    sleep 8
    curl -sf http://localhost:11434/api/tags >/dev/null 2>&1 && OLLAMA_OK=1
    log "ollama reachable: $OLLAMA_OK"
  fi
else
  log "NOTE: ollama not found -> local tiers will be SKIPPED"
fi

pull_models() {
  for tag in mistral:7b llama3.1:8b qwen3.5:27b nemotron-3-nano:30b; do
    log "  pulling $tag"
    ollama pull "$tag" >> "$LOG_DIR/ollama_pull.log" 2>&1 \
      || log "  WARN: could not pull $tag (will be skipped if unavailable)"
  done
}

SKIP_SMOKE=0
for arg in "$@"; do [ "$arg" = "--skip-smoke" ] && SKIP_SMOKE=1; done

if [ "$SKIP_SMOKE" = "0" ]; then
  TIERS=""
  [ "$PAID_OK" = "1" ]   && TIERS="$TIERS paid"
  [ "$OLLAMA_OK" = "1" ] && TIERS="$TIERS local_small local_large"
  if [ -n "$TIERS" ]; then
    log "START  00_smoke_test (preflight)"
    if [ "$OLLAMA_OK" = "1" ]; then pull_models; fi
    if python smoke_test.py --tier $TIERS -n 2 2>&1 | tee -a "$LOG_DIR/00_smoke_test.log"; then
      log "OK     00_smoke_test - all models healthy"
    else
      log "FAILED 00_smoke_test - one or more models are BROKEN"
      log "ABORT: fix or remove the broken models in config.yaml, then re-run."
      log "       (to run anyway: bash run_all.sh --skip-smoke)"
      exit 1
    fi
  fi
fi

if [ "$PAID_OK" = "1" ]; then
  stage "01_paid_assessment"    python run_assessment.py --tier paid
  stage "02_paid_termdropping"  python term_dropping.py  --tier paid
else
  log "SKIP   paid tier (missing keys)"
fi

if [ "$OLLAMA_OK" = "1" ]; then
  if [ "$SKIP_SMOKE" = "1" ]; then
    log "START  00_pull_models"
    pull_models
    log "OK     00_pull_models"
  fi

  stage "03_local_small_assessment"   python run_assessment.py --tier local_small
  stage "04_local_small_termdropping" python term_dropping.py  --tier local_small
  stage "05_local_large_assessment"   python run_assessment.py --tier local_large
  stage "06_local_large_termdropping" python term_dropping.py  --tier local_large
else
  log "SKIP   local tiers (ollama unavailable)"
fi

DIALOGUE_MODELS=""
[ "$PAID_OK" = "1" ]   && DIALOGUE_MODELS="$DIALOGUE_MODELS claude-sonnet-5"
[ "$OLLAMA_OK" = "1" ] && DIALOGUE_MODELS="$DIALOGUE_MODELS mistral-7b llama3.1-8b"
if [ -n "$DIALOGUE_MODELS" ]; then
  stage "07_dialogues" python run_dialogues.py --models $DIALOGUE_MODELS
else
  log "SKIP   dialogues (no usable models)"
fi

stage "08_analyze" python analyze.py
stage "09_termdropping_analysis" python term_dropping.py --analyze

log "================ run_all.sh finished ================"
log "Tables and figures are in ./analysis/"
log "Run 'bash status.sh' for a summary."
