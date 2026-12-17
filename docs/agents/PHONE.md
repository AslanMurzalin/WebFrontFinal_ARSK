# Phone-to-dev intake

The Telegram webhook validates `X-Telegram-Bot-Api-Secret-Token` and normalizes
text or mock voice input. The adapter `run_phone_trigger` in
`src/webfront/orchestrator.py` creates a `phone-triggered` GitHub Issue, starts
the durable issue run in an isolated worktree, advances it through configured
handlers, and returns the issue URL plus an injected PR URL resolver result.
The FastAPI endpoint calls an optional `app.state.phone_dev_handler`, so
production wiring can be configured at startup without putting tokens in source.

CI tests use fake adapters. Live Telegram delivery, GitHub credentials, an
actual agent run, and a deployed preview are **not run** by unit tests.
