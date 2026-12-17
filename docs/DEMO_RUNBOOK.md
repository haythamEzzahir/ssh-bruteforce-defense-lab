# 3-machine demo runbook (one command per machine per scenario)

Everything below runs **only on our own lab machines** over Tailscale.

```
P2 (Kali)  ──hydra──>  P1 (Ubuntu target) ──events──> Backend (P3) ──stats──> Dashboard
   100.111.216.88          100.66.147.38         <P3_TAILSCALE_IP>:8000      any browser
```

The three helpers are:

| Script | Runs on | What it does |
|---|---|---|
| `scripts/backend_scenario.sh` | backend host | starts FastAPI with a fresh DB for `A`, `B1` or `B2` |
| `scripts/demo_scenario.sh` | P1 target | resets the server into `A`, `B1` or `B2` state |
| `scripts/attack_scenario.sh` | P2 Kali | runs hydra and saves the output to `logs/attack_<scenario>.txt` |

---

## One-time preparation

### Backend host (P3, or P1's VM while P3 is not ready)

```bash
cd <project folder>
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt
export API_KEY='<shared secret>'       # use the SAME key on P1
```

### P1 target (Ubuntu)

Make sure the shipper and fail2ban are running:

```bash
sudo systemctl enable --now fail2ban event-shipper
```

Point the shipper/ban notifier at the backend:

```bash
sudo tee /opt/bruteforce/backend.env >/dev/null <<'EOF'
API_URL=http://<BACKEND_IP>:8000/events
API_KEY=<same shared secret>
EOF
sudo systemctl restart event-shipper fail2ban
```

- While the backend runs on the VM itself: `API_URL=http://127.0.0.1:8000/events`
- When P3 hosts it: `API_URL=http://<P3_TAILSCALE_IP>:8000/events`

### P2 (Kali)

Check the wordlist and hydra:

```bash
ls ~/bruteforce-lab/wordlist.txt
hydra -h | head -n 2
```

Open the dashboard (it is currently served from the VM):

```
http://100.66.147.38:8080
```

In the **API endpoint** box set `http://<BACKEND_IP>:8000` and click Refresh.
It then auto-refreshes every 3 seconds.

---

## Run one scenario (3 commands, in this order)

Pick `A`, `B1` or `B2` and use the **same word** in all three commands.

### 1 — Backend host

```bash
bash scripts/backend_scenario.sh A --reset    # or B1 / B2
```

Expected: `Backend scenario A ready` and a `/stats/summary` with zeros.

### 2 — P1 target

```bash
sudo bash scripts/demo_scenario.sh A          # or B1 / B2
```

Expected: `deny = 0`, fail2ban `inactive` for A; `deny = 3` for B1/B2;
fail2ban `active` only for B2; empty ban list; `READY`.

### 3 — P2 Kali

```bash
bash scripts/attack_scenario.sh A             # or B1 / B2
```

Press Enter when ready. When hydra stops, screenshot the dashboard immediately.

---

## What the dashboard should show

| Scenario | Failed attempts | Successful login | Banned IPs | Status pill |
|---|---|---|---|---|
| **A** | ~100+ | yes (`soleil1`) | 0 | Alert: failed logins detected |
| **B1** | a handful | no | 0 | Alert + "Account lockout" in Recent events |
| **B2** | ~3–8 | no | 1 (`100.111.216.88`) | Protected: active ban in place |

The backend keeps one SQLite file per scenario:

```
events_A.db    events_B1.db    events_B2.db
```

`--reset` only deletes that scenario's own file, so switching scenarios never
destroys the other results. The files are git-ignored — never commit them or the API key.

---

## Switching back to earlier results

No attack needed — just restart the backend with the saved DB:

```bash
bash scripts/backend_scenario.sh A      # shows Scenario A again
bash scripts/backend_scenario.sh B2     # shows Scenario B2 again
```

The dashboard refreshes automatically within 3 seconds.

---

## Current lab state (while waiting for P3)

- Target VM: `100.66.147.38`
- Kali: `100.111.216.88`
- Backend: running on the **VM** at `100.66.147.38:8000` (key `lab-secret-2026`)
- Dashboard: `http://100.66.147.38:8080`
- P1's `backend.env` therefore uses `API_URL=http://127.0.0.1:8000/events`

When P3 starts his backend, change `API_URL` on P1 to `http://<P3_IP>:8000/events`,
restart `event-shipper fail2ban`, and set the dashboard API base to the same IP.
