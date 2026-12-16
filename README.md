# Brute-Force Attack Detection and Blocking (SSH Defense Lab)

Safe lab that simulates SSH brute-force attacks and demonstrates automated detection/blocking (PAM + fail2ban), with a FastAPI backend for event logging/email alerts and a live dashboard for before/after analysis.

## Team roles
- **P1 (Defender):** target server, PAM + fail2ban protection, event shipper to backend.
- **P2 (Attacker & Dashboard):** hydra attack scenarios (A/B1/B2), before/after evidence, live dashboard.
- **P3 (Backend & Docs):** FastAPI + SQLite API, analysis, email alert, README/demo.

## Architecture
```
Attacker (Kali, hydra) --SSH guesses--> Target (Ubuntu: SSH + PAM + fail2ban)
                                              |
                                    failed_login / ban events (JSON)
                                              v
                                     Backend (FastAPI + SQLite) --email alert
                                              |
                                              v
                                      Dashboard (HTML/JS)
```

## Scenarios
- **A (unprotected):** attack runs freely, password found.
- **B1 (PAM lockout):** account locked after 3 failures.
- **B2 (PAM + fail2ban):** attacker IP banned after 3 failures.

## Quick start
### Backend (P3)
```bash
pip install -r backend/requirements.txt
uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

### Dashboard (P2)
```bash
python -m http.server 8080 -d dashboard
# open http://localhost:8080 and set API base in dashboard/app.js
```

### Target server scripts (P1, run on Ubuntu target)
```bash
sudo bash scripts/setup_unprotected.sh   # Scenario A
sudo bash scripts/setup_protected.sh     # Scenario B
```

## Results (to fill)
| | A: unprotected | B1: PAM lockout | B2: PAM + fail2ban |
|---|---|---|---|
| Attempts before stop | 101 (password found) | | |
| Password found | yes (`soleil1`) | | |
| Attacker IP banned | no | | |
| Time to stop | 101.35s (real) | | |

## Repo layout
- `config/` - faillock, jail.local, sshd hardening, fail2ban action
- `scripts/` - setup scripts, event shipper, sender, analysis, mock backend
- `backend/` - FastAPI app
- `dashboard/` - live dashboard
- `logs/` - exported scenario logs/reports
- `docs/` - diagram and demo material

## Safety
All attacks are performed only against our own lab machines.
