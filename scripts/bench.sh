#!/usr/bin/env bash
# One evaluation suite at one clean commit -> eval/results/<sha>/<set>/ (committed, unlike eval/reports).
#   scripts/bench.sh qvh_val|human
# Every report carries provenance; the closing comparison is refused if any pair is not comparable.
set -euo pipefail
SET=${1:?usage: bench.sh qvh_val|human}
cd "$(dirname "$0")/.."
if [ -n "$(git status --porcelain -- backend/scenepeek backend/alembic eval/experiments)" ]; then
  echo "refusing: uncommitted changes under backend/ or eval/experiments (results must map to a commit)" >&2
  exit 1
fi
SHA=$(git rev-parse --short HEAD)
OUT=eval/results/$SHA/$SET
mkdir -p "$OUT"
case $SET in
  qvh_val) SPECS="qvh_val qvh_val_text_only qvh_val_siglip_only qvh_val_no_rerank" ;;
  human)   SPECS="human human_text_only human_siglip_only human_no_rerank human_no_visual" ;;
  *) echo "unknown set $SET" >&2; exit 1 ;;
esac
cd backend
for s in $SPECS; do
  uv run scenepeek eval run -c ../eval/experiments/$s.yaml -o ../$OUT/$s.json > ../$OUT/$s.log 2>&1
  echo "ran $s"
done
uv run scenepeek eval baselines -c ../eval/experiments/$SET.yaml | tee ../$OUT/baselines.txt
for b in random whole_clip oracle_segment bm25; do
  [ -f ../eval/reports/${SET}__$b.json ] && mv ../eval/reports/${SET}__$b.json ../$OUT/
done
uv run scenepeek eval compare $(for s in $SPECS; do echo ../$OUT/$s.json; done) $(ls ../$OUT/${SET}__*.json) \
  > ../$OUT/compare.md
echo "wrote $OUT"
