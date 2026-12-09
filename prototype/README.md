# Prototype: educator assistant (command line)

A small Python 3.10+ program. You pick a role (teacher, principal or superintendent), type a request and get an answer.

## Run in mock mode (default, no key needed)
```powershell
python app.py
```
Pick a role number, then type a request. The answer is a canned reply labeled `[MOCK RESPONSE ...]`.

## Run the tests (no network, no packages needed)
```powershell
python -m unittest
```

## Live mode (calls Anthropic, needs the `anthropic` package)
```powershell
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:AI_MODE = "live"
$env:ANTHROPIC_API_KEY = "YOUR_API_KEY_HERE"
$env:AI_MODEL = "YOUR_MODEL_NAME_HERE"
python app.py
```
The app reads only environment variables (see `.env.example`). It does not read the `.env` file.
If the key or model is missing, it stops with a clear message and makes no call.

## How errors are handled
- Auth, permission, rate-limit, timeout, connection and server errors each show a short friendly message.
- Rate-limit, timeout, connection and 5xx errors are retried up to 3 times (waits of 1, 2 and 4 seconds). Auth and permission errors are never retried.
- The log line shows only role, status, latency and error type. It never shows the request text or the key.
