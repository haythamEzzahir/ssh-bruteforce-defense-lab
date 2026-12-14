# Role P2: Attacker and Dashboard

*Project 8: Brute-Force Attack Detection and Blocking | Linux System Administration | Team of 3*

**Your mission:** attack the server in both scenarios, produce the before/after evidence, and build the dashboard that makes it all visible for the demo.

---

## 1. What you deliver

| # | Deliverable | Used by |
|---|---|---|
| 1 | Kali VM with hydra and a working wordlist | you, for the attacks |
| 2 | Scenario A results (unprotected): attempts, time, password found | the README, P3 |
| 3 | Scenario B1/B2 results (protected): attempts, time, banned | the README, P3 |
| 4 | Screenshots of every run | the README, the video |
| 5 | **The dashboard** reading the backend API | the demo |

---

## 2. Step 0: Agree the contract with the team (first call)

Before anything, confirm with P1 and P3:

- **Target IP:** P1's Tailscale address for the Ubuntu server
- **Test user and password:** `utilisateur_faible` / `soleil1`
- **Backend API URL:** e.g. `http://BACKEND_IP:8000`
- **API key:** the shared secret, only if your dashboard also needs to call the API directly

---

## 3. Step 1: Prepare Kali and the wordlist

```bash
sudo apt update && sudo apt install -y hydra
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up          # do NOT use --ssh
tailscale ip -4            # your own Tailscale address, for reference
```

`wordlist.txt`: 50 to 200 passwords, **with `soleil1` inside** so Scenario A succeeds. You can trim a public list:

```bash
head -n 100 /usr/share/wordlists/rockyou.txt > wordlist.txt
echo "soleil1" >> wordlist.txt
```

Test connectivity first:

```bash
ping TARGET_TAILSCALE_IP
ssh utilisateur_faible@TARGET_TAILSCALE_IP   # should prompt for a password
```

---

## 4. Step 2: Scenario A — the attack succeeds (unprotected server)

Coordinate with P1 on a call; they need to confirm the server is in the "unprotected" state.

```bash
time hydra -l utilisateur_faible -P wordlist.txt -t 4 ssh://TARGET_TAILSCALE_IP
```

Record immediately:

- Number of attempts tried
- Time taken (`time` gives it)
- Password found: **yes**
- Screenshot of the hydra output showing the found password

Ask P1 to export `auth.log` right after (`logs/auth_scenario_A.log`).

---

## 5. Step 3: Scenario B — the attack is stopped (protected server)

Wait for P1 to confirm PAM lockout, fail2ban and SSH hardening are active, and that the account/IP have been reset (`faillock --reset`, `unbanip`).

### B1: PAM lockout only (if P1 disables fail2ban temporarily to show this layer alone)

```bash
hydra -l utilisateur_faible -P wordlist.txt -t 4 ssh://TARGET_TAILSCALE_IP
```

Expected: after 3 failures, even the **correct password is refused** (account locked). Screenshot the hydra output stalling/refusing, and ask P1 for `faillock --user utilisateur_faible` output.

### B2: PAM + fail2ban

```bash
hydra -l utilisateur_faible -P wordlist.txt -t 4 ssh://TARGET_TAILSCALE_IP
```

Expected: your IP gets **banned after 3 attempts**, further connections **time out**. Screenshot the hydra output showing it stuck/refused, and ask P1 for `fail2ban-client status sshd`.

Record the same numbers as Scenario A for both B1 and B2 (attempts before stop, password found, banned: yes/no, time to stop).

---

## 6. Step 4: Results table (hand this to P3)

| | A: unprotected | B1: PAM lockout | B2: PAM + fail2ban |
|---|---|---|---|
| Attempts before stop | e.g. 200 | 3, then locked | 3 |
| Password found | yes | no | no |
| Attacker IP banned | no | no | yes |
| Time to stop | not stopped | seconds | seconds |

---

## 7. Step 5: Build the dashboard

Keep it simple: a single HTML page (optionally with a small chart library) that reads the backend API and refreshes periodically. No framework needed.

**What it should show:**

- Status badge: 🔴 "Under attack" → 🟢 "Protected" (based on recent `ban` events)
- Top attacking IPs (count of `failed_login` events grouped by IP)
- Attempts over time (simple line/bar chart)
- List of currently banned IPs
- A live feed of the most recent events

**Minimal example** (`dashboard/index.html`), assuming the backend exposes `GET /stats/top-ips`, `GET /stats/attempts-over-time`, `GET /stats/banned`, `GET /events/recent`:

```html
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>Brute-Force Dashboard</title>
<style>
  body { font-family: sans-serif; background: #111; color: #eee; padding: 20px; }
  .status { font-size: 1.5em; margin-bottom: 20px; }
  table { border-collapse: collapse; width: 100%; margin-bottom: 20px; }
  td, th { border: 1px solid #444; padding: 6px 10px; text-align: left; }
</style>
</head>
<body>
  <div class="status" id="status">Loading...</div>
  <h3>Top attacking IPs</h3>
  <table id="top-ips"><thead><tr><th>IP</th><th>Attempts</th></tr></thead><tbody></tbody></table>
  <h3>Banned IPs</h3>
  <table id="banned"><thead><tr><th>IP</th><th>Since</th></tr></thead><tbody></tbody></table>
  <h3>Recent events</h3>
  <table id="recent"><thead><tr><th>Time</th><th>Type</th><th>IP</th><th>User</th></tr></thead><tbody></tbody></table>

<script>
const API = "http://BACKEND_IP:8000";

async function refresh() {
  const [topIps, banned, recent] = await Promise.all([
    fetch(`${API}/stats/top-ips`).then(r => r.json()),
    fetch(`${API}/stats/banned`).then(r => r.json()),
    fetch(`${API}/events/recent`).then(r => r.json())
  ]);

  document.getElementById("status").textContent =
    banned.length > 0 ? "🟢 Protected — active ban(s) in place" : "🔴 Under attack / no ban yet";

  document.querySelector("#top-ips tbody").innerHTML =
    topIps.map(r => `<tr><td>${r.ip}</td><td>${r.count}</td></tr>`).join("");

  document.querySelector("#banned tbody").innerHTML =
    banned.map(r => `<tr><td>${r.ip}</td><td>${r.since}</td></tr>`).join("");

  document.querySelector("#recent tbody").innerHTML =
    recent.map(r => `<tr><td>${r.timestamp}</td><td>${r.type}</td><td>${r.ip}</td><td>${r.username || ""}</td></tr>`).join("");
}

refresh();
setInterval(refresh, 3000);
</script>
</body>
</html>
```

Serve it with anything simple:

```bash
python3 -m http.server 8080
```

**If P3's API endpoints differ**, adjust the `fetch` URLs and the field names — agree on the exact response shape with P3 early so you're not blocked.

**Fallback if the backend isn't ready in time:** have the dashboard read a static `events.json` file that P1 exports from the logs, so the visual still works for the demo even without live API calls.

---

## 8. Timeline (about 5 hours)

| Time | Task |
|---|---|
| 0:00 | Kickoff call: target IP, API URL, test credentials |
| 0:30 | Kali ready, Tailscale connected, wordlist built and verified |
| 1:00 | Dashboard skeleton (static layout, no live data yet) |
| 2:00 | Scenario A live with P1, numbers and screenshots recorded |
| 2:45 | Dashboard wired to the backend (or mock data), tested |
| 3:15 | Wait for P1's protection layers |
| 4:00 | Scenario B1 and B2 live with P1, numbers and screenshots recorded |
| 4:45 | Dashboard final check, showing the real before/after state |
| 5:00 | Final call: demo rehearsal |

---

## 9. Checklist: your role is done when

- [ ] Hydra finds the password in Scenario A
- [ ] Hydra is stopped in B1 (account locked) and B2 (IP banned)
- [ ] Every run has its numbers recorded and a screenshot
- [ ] The dashboard shows top IPs, banned IPs, attempts over time, and a live feed
- [ ] The dashboard's status badge flips correctly between attack and protected states

---

## 10. Common pitfalls

- **Can't reach the target:** check Tailscale is up on both VMs (`tailscale status`), and that P1 didn't enable `tailscale up --ssh`.
- **Hydra too noisy/slow:** keep `-t 4` or lower; too many threads can trigger unrelated connection errors.
- **Password not found in Scenario A:** double-check `soleil1` is actually in `wordlist.txt`.
- **Dashboard shows nothing:** check the browser console for CORS errors — ask P3 to enable CORS on the backend for your dashboard's origin.
- **You get banned too early:** confirm with P1 that `ignoreip` does not include your own IP by mistake (it shouldn't — you want to get banned).

---

## 11. What you hand over

- **To P1:** feedback on connectivity issues and timing for each scenario.
- **To P3:** the before/after numbers, screenshots, and your dashboard's expected API response shape.
- **To the whole team:** the dashboard file and the results table for the README.
