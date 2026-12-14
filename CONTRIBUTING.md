# Contributing

1. Create a branch for the change and describe the problem before changing behaviour.
2. Keep API route handlers thin; put domain logic in `app/services/`.
3. Preserve source provenance and never label generated or inferred observations as official source data.
4. Add tests for schema, validation, aggregation or model changes.
5. Run `python -m pytest -q` and `python -m compileall -q app tests scripts` before opening a pull request.
6. Update the relevant architecture, data dictionary or model-card documentation when contracts change.

Do not commit `.env`, database dumps, API keys or private source extracts.
