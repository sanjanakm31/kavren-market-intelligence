.PHONY: install run test lint seed migrate docker-up docker-down
install:
	python -m pip install -r requirements.txt
run:
	uvicorn app.main:app --reload --port 8011
seed:
	python -m app.cli seed-if-empty
migrate:
	alembic upgrade head
test:
	pytest -q
lint:
	python -m compileall -q app tests scripts

docker-up:
	docker compose up --build -d

docker-down:
	docker compose down
