#!/usr/bin/env bash
set -u

echo "=================== AAAI-27 run status ==================="
echo

if pgrep -f "^python[0-9.]* (run_assessment|term_dropping|run_dialogues)\.py" >/dev/null 2>&1; then
  echo "STATE: RUNNING"
  pgrep -af "^python[0-9.]* (run_assessment|term_dropping|run_dialogues)\.py" | sed 's/^/       /'
else
  echo "STATE: idle (nothing running)"
fi
echo

echo "--- stage log (last 15 lines) ---"
[ -f logs/run_all.log ] && tail -15 logs/run_all.log || echo "  no logs yet"
echo

echo "--- assessment progress (expect 130 per file) ---"
if compgen -G "results/*__*.jsonl" >/dev/null; then
  for f in results/*__*.jsonl; do
    case "$(basename "$f")" in dialogues__*) continue;; esac
    total=$(wc -l < "$f")
    errs=$(grep -c '\[ERROR\]' "$f" 2>/dev/null) || errs=0
    ok=$((total - errs))
    printf "  %-42s %4d done" "$(basename "$f")" "$ok"
    [ "$errs" -gt 0 ] && printf "  (%d errors to retry)" "$errs"
    echo
  done
else
  echo "  none yet"
fi
echo

echo "--- term dropping (expect 48 per model: 12 pairs x 2 variants x 2 conditions) ---"
if [ -f results/term_dropping.jsonl ]; then
  awk -F'"model": "' '{split($2,a,"\""); print a[1]}' results/term_dropping.jsonl \
    | sort | uniq -c | sed 's/^/  /'
else
  echo "  none yet"
fi
echo

echo "--- dialogues (expect 20 per model: 10 personas x 2 conditions) ---"
if compgen -G "results/dialogues__*.jsonl" >/dev/null; then
  for f in results/dialogues__*.jsonl; do
    printf "  %-42s %4d\n" "$(basename "$f")" "$(wc -l < "$f")"
  done
else
  echo "  none yet"
fi
echo

echo "--- analysis outputs ---"
if compgen -G "analysis/*" >/dev/null; then
  ls -1 analysis/ | sed 's/^/  /'
else
  echo "  none yet"
fi
echo
echo "If anything shows errors, just re-run:  bash run_all.sh"
echo "It skips finished work and retries only the failures."
