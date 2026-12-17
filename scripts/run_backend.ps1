# Run backend locally (default key: change-me)
$env:API_KEY = if ($env:API_KEY) { $env:API_KEY } else { "change-me" }
$env:DB_PATH = if ($env:DB_PATH) { $env:DB_PATH } else { "events.db" }
$port = if ($env:PORT) { $env:PORT } else { "8000" }
python -m uvicorn backend.main:app --host 0.0.0.0 --port $port
