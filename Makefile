.PHONY: up down logs migrate api-dev worker web-dev install test lint eval eval-real seed eval-suite bench qvh-import observability

N ?= 1

install:
	cd backend && uv sync --extra ml --extra dev --extra bench
	cd frontend && npm install

up:
	docker compose up -d postgres s3 api web

down:
	docker compose down

logs:
	docker compose logs -f api web

migrate:
	cd backend && uv run scenepeek migrate

api-dev:
	cd backend && uv run scenepeek api --reload

worker:
	cd backend && for i in $$(seq 1 $(N)); do uv run scenepeek worker & done; wait

web-dev:
	cd frontend && npm run dev

test:
	cd backend && uv run pytest -q

lint:
	cd backend && uv run ruff check scenepeek tests

eval:
	cd backend && uv run scenepeek eval run -c ../eval/experiments/synthetic.yaml

# Ablation suite for one dataset (SET = human | auto | qvh_val): lane on/off + rerank + fusion method,
# then a paired-bootstrap comparison. Specs live in eval/experiments/<SET>_<variant>.yaml; the variant
# list is per set because not every set has every variant (captions/temporal need opt-in indexing).
SET ?= human
VARIANTS_human = text_only siglip_only no_visual no_ocr no_lexical no_rerank rrf ocr_damped visual_damped
VARIANTS_auto = text_only no_visual no_ocr no_lexical no_rerank rrf ocr_damped visual_damped
VARIANTS_qvh_val = text_only siglip_only no_visual no_rerank rrf router_fixed
VARIANTS ?= $(VARIANTS_$(SET))
eval-suite:
	cd backend && uv run scenepeek eval run -c ../eval/experiments/$(SET).yaml
	cd backend && for v in $(VARIANTS); do uv run scenepeek eval run -c ../eval/experiments/$(SET)_$$v.yaml; done
	cd backend && uv run scenepeek eval compare ../eval/reports/$(SET).json $(foreach v,$(VARIANTS),../eval/reports/$(SET)_$(v).json)

# QVHighlights: annotations go in data/qvhighlights/ (moment_detr release), videos come via yt-dlp.
# The subsets are fixed and persisted (eval/subsets/*.txt) so every experiment sees the same clips.
qvh-import:
	cd backend && uv run scenepeek dataset import qvhighlights --dir ../data/qvhighlights --split val --ids-file ../eval/subsets/qvh_val_150.txt
	cd backend && uv run scenepeek dataset import qvhighlights --dir ../data/qvhighlights --split train --ids-file ../eval/subsets/qvh_train_250.txt
	cd backend && uv run scenepeek dataset fetch qvhighlights --split val
	cd backend && uv run scenepeek dataset fetch qvhighlights --split train

# The reproducible suite: fixed specs + model-free baselines at one clean commit, into
# eval/results/<sha>/<SET>/ (committed). See eval/PROTOCOL.md.
bench:
	./scripts/bench.sh $(SET)

observability:
	docker compose --profile observability up -d prometheus grafana
