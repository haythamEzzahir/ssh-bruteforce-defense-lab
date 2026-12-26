#!/usr/bin/env python3
"""Build the team's final report from one structured source.

Outputs:
  - SSH_Defense_Lab_Final_Report.docx   (Word)
  - SSH_Defense_Lab_Final_Report.html   (print-ready HTML -> PDF via Chrome)
  - final_report.tex                    (Overleaf-ready LaTeX)

No secrets or private API keys are included in the report.
"""
from __future__ import annotations

import html
import os
import re
from pathlib import Path

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

NAVY = "1F3864"
BLUE = "2E86C1"
GREEN = "1E8449"
RED = "B03A2E"
LIGHT = "F4F6F8"
BORDER = "C9D3DF"
MUTED = "5A6B7C"

TITLE = "Brute-Force Attack Detection and Automatic Blocking on SSH"
SUBTITLE = "Linux System Administration — Mini Project (Project 8) · Final Technical Report"
REPO = "https://github.com/haythamEzzahir/ssh-bruteforce-defense-lab"
COMMIT = "fc28a92"

# ---------------------------------------------------------------------------
# Report content: one canonical structure rendered to all three formats
# ---------------------------------------------------------------------------

SECTIONS: list[dict] = []


def sec(num: str, title: str, blocks: list) -> None:
    SECTIONS.append({"num": num, "title": title, "blocks": blocks})


def p(text: str) -> tuple:
    return ("p", text)


def h2(text: str) -> tuple:
    return ("h2", text)


def bullets(items: list[str]) -> tuple:
    return ("bullets", items)


def numbered(items: list[str]) -> tuple:
    return ("numbered", items)


def table(headers: list[str], rows: list[list[str]]) -> tuple:
    return ("table", {"headers": headers, "rows": rows})


def code(text: str) -> tuple:
    return ("code", text.strip("\n"))


def callout(text: str) -> tuple:
    return ("callout", text)


def figure(path: str, caption: str) -> tuple:
    return ("figure", (path, caption))


sec("1", "Executive Summary", [
    p("This project builds and validates a complete SSH brute-force detection and response system inside a private, three-machine lab. We attacked our own Ubuntu server with Hydra, recorded the raw authentication logs, hardened the server with PAM account lockout and fail2ban IP banning, streamed every authentication event to a FastAPI backend over Tailscale, and visualised the attack in real time on a web dashboard."),
    p("The central result is a controlled before/after comparison across three scenarios. In Scenario A (unprotected), Hydra guessed the lab password `soleil1` for user `utilisateur_faible` after 101 attempts in 101.35 seconds with no lockout and no ban. In Scenario B1 (PAM lockout only), the account locked after three consecutive failures and no valid password was found, while the attacker IP stayed unbanned. In Scenario B2 (PAM + fail2ban), the attacker IP was banned at the firewall after three failures; a clean live run produced 6 failed events in 4 seconds, 0 successful logins, and 1 active ban, and the dashboard flipped to its green 'protected' status."),
    callout("Key outcome: the combination of account-level lockout (PAM) and IP-level blocking (fail2ban), backed by structured event collection and alerting, reduced a successful 101-attempt compromise into a 4-second automatic block with zero successful logins."),
    p("All three roles delivered working, integrated code in a single GitHub repository on `main` (commit `fc28a92`): P1 built the defender and event senders, P2 ran the attacks and built the dashboard, and P3 built the backend API, analysis logic, email alerts, and shared documentation."),
])

sec("2", "Objectives and Ethical Scope", [
    p("The assignment asks a team of three to demonstrate, with reproducible evidence, that a Linux SSH server can be protected against automated password guessing. The intended learning outcomes cover Linux system administration (PAM, fail2ban, systemd, nftables, SSH configuration), offensive security tooling in an authorised lab (Hydra), and backend/web development (FastAPI, SQLite, REST API, live dashboard, SMTP alerts)."),
    bullets([
        "Build an unprotected SSH target and demonstrate that a password-guessing attack succeeds (Scenario A).",
        "Configure layered defences — PAM `pam_faillock`, fail2ban with a custom notification action, and SSH hardening — and prove they stop the same attack (Scenarios B1 and B2).",
        "Ship authentication and ban events as JSON to a central backend secured by a shared API key.",
        "Store, analyse and alert on events (suspicious IPs and bans), and expose stable statistics endpoints.",
        "Visualise the attack live on a dashboard that polls the API every 3 seconds.",
        "Quantify the before/after difference from raw logs and backend statistics, with a reproducible demo.",
    ]),
    callout("Ethical scope: every attack was executed exclusively against our own lab virtual machines over a private Tailscale tailnet. No external host was scanned or attacked. The test credential `utilisateur_faible / soleil1` is a deliberately weak dummy account created only for this lab. The shared API key is stored in environment variables on the hosts and is never committed to Git."),
])

sec("3", "Architecture and Team Roles", [
    p("The lab consists of three machines connected over Tailscale. P2 sends SSH password guesses to P1. P1 emits structured JSON events from two independent sources — a live auth-log shipper and a fail2ban action — and posts them to P3's FastAPI backend with an `X-API-Key` header. P3 stores them in SQLite, analyses them, sends email alerts in a background thread, and serves the statistics that P2's browser dashboard polls. Figure 1 shows the full pipeline."),
    figure("architecture.png", "Three-machine architecture: attack path, event pipeline, alerting and dashboard."),
    table(
        ["Machine / Role", "Tailscale address", "Responsibility"],
        [
            ["P1 — Ubuntu target (Defender)", "100.66.147.38", "SSH, test user, PAM faillock, fail2ban, nftables, event_shipper.py, send_event.py"],
            ["P2 — Kali attacker (Attacker & Dashboard)", "100.111.216.88", "Hydra wordlist attacks, timing and screenshots, dashboard/ HTML/JS"],
            ["P3 — Backend host (Backend & Docs)", "100.111.154.49:8000", "FastAPI + SQLite, analysis, SMTP alerts, API contract, README, tests"],
        ],
    ),
    h2("3.1 Role ownership and handovers"),
    table(
        ["Role", "Produces", "Hands over"],
        [
            ["P1 Defender & Event Sender", "Target VM, PAM/fail2ban/SSH configs, event shipper, ban notifier, exported auth logs, scenario scripts", "A target ready for A / B1 / B2; a live JSON event stream in the agreed format"],
            ["P2 Attacker & Dashboard", "Hydra scenarios and measured results, wordlist, live dashboard UI", "Before/after numbers, screenshots, dashboard data requirements"],
            ["P3 Backend & Docs", "FastAPI REST backend, SQLite storage, analysis + alerts, analyse.sh, API contract, README", "Event schema and reachable POST /events URL to P1; read endpoints to P2"],
        ],
    ),
    p("The three roles agreed upfront on the event schema, the API address and the test scenarios (documented in `docs/API.md` and `PROJECT_IDEA_AND_ROLES.md`), which allowed independent development and clean integration."),
])

sec("4", "Experimental Environment and Scenarios", [
    table(
        ["Item", "Value / Detail"],
        [
            ["Target OS", "Ubuntu virtual machine with OpenSSH (`sshd`), PAM, rsyslog, fail2ban and nftables"],
            ["Attacker OS", "Kali Linux virtual machine with `hydra` and `sshpass`"],
            ["Network", "Private Tailscale tailnet (WireGuard / DERP relay); no public SSH exposure"],
            ["Test account", "`utilisateur_faible` with lab-only password `soleil1`"],
            ["Wordlist", "`~/bruteforce-lab/wordlist.txt` — 101 entries, `soleil1` is the last entry"],
            ["Attack command", "`time hydra -l utilisateur_faible -P ~/bruteforce-lab/wordlist.txt -t 4 ssh://100.66.147.38`"],
            ["Backend", "`uvicorn backend.main:app --host 0.0.0.0 --port 8000`, FastAPI + SQLite"],
            ["Event auth", "`X-API-Key` header checked with `secrets.compare_digest`"],
        ],
    ),
    h2("4.1 The three scenarios"),
    table(
        ["Scenario", "PAM faillock", "fail2ban", "Expected behaviour"],
        [
            ["A — unprotected", "disabled (`deny = 0`)", "stopped", "Hydra runs freely and finds the password; the backend still detects and alerts on the suspicious IP."],
            ["B1 — account lockout", "`deny = 3`, `unlock_time = 120`", "stopped", "Account locks after 3 failures; no valid login; attacker IP is not banned."],
            ["B2 — full protection", "`deny = 3`, `unlock_time = 120`", "active (`maxretry = 3`, `bantime = 600`)", "Account locks AND attacker IP is rejected by nftables for 10 minutes; ban event and email alert are emitted."],
        ],
    ),
    p("Note on links: traffic between the Kali VM and the Ubuntu VM traverses a Tailscale DERP relay in the lab, which adds latency compared with a LAN. This explains why 101 attempts took 101.35 seconds; the number of attempts, not the wall-clock speed, is the meaningful measure of protection."),
])

sec("5", "Implementation — P1 Defender and Event Sender", [
    p("P1 prepared the target in two layers: preventative controls on the host, and an event-export pipeline that feeds the backend without blocking the SSH daemon."),
    h2("5.1 Preventative controls"),
    table(
        ["Control", "Configuration file", "Parameters", "Effect"],
        [
            ["PAM account lockout", "`/etc/security/faillock.conf`", "`deny = 3`, `unlock_time = 120`, `fail_interval = 900`", "Locks the account after 3 consecutive failures for 120 s"],
            ["fail2ban jail", "`/etc/fail2ban/jail.local`", "`[sshd] maxretry = 3`, `findtime = 60`, `bantime = 600`", "Bans an IP for 10 min after 3 failures in 60 s"],
            ["fail2ban action", "`/etc/fail2ban/action.d/notify_backend.conf`", "`actionban` / `actionunban` call `send_event.py`", "Emits `ban` and `unban` events to the backend"],
            ["SSH hardening", "`/etc/ssh/sshd_config.d/00-bruteforce-hardening.conf`", "`MaxAuthTries 3`, `LoginGraceTime 20`, `PermitRootLogin no`, `PasswordAuthentication yes`, `UsePAM yes`", "Shrinks the attack surface while keeping password login enabled for the demo"],
        ],
    ),
    p("Password authentication is intentionally left enabled: disabling it would make the Hydra comparison impossible. Moving to key-only authentication is listed as future work in Section 9."),
    h2("5.2 Event shipping pipeline"),
    p("Two small Python programs provide the complete event feed, configured through `/opt/bruteforce/backend.env` (`API_URL`, `API_KEY`) so that no secret is hard-coded:"),
    bullets([
        "`scripts/event_shipper.py`, installed as the `event-shipper` systemd service: tails `/var/log/auth.log` (handling truncation and rotation) and POSTs `failed_login`, `successful_login` and `lockout` events. If the backend is temporarily unreachable, events are appended to `/var/log/shipper_fallback.log` instead of being lost.",
        "`scripts/send_event.py`, invoked by the fail2ban `notify_backend` action on every ban/unban: POSTs `ban` and `unban` events with the attacker IP and a 3-second timeout so fail2ban is never stalled by SMTP or network latency.",
    ]),
    p("Both use the exact schema agreed with P3: `type`, `ip`, `username`, ISO-8601 `timestamp`, `host`. Reference copies of all configuration files live under `config/`, and `scripts/demo_scenario.sh` resets the host into a clean A, B1 or B2 state with one command (unban, reset `faillock`, truncate `auth.log`, apply scenario config, restart services)."),
])

sec("6", "Implementation — P2 Attacker and Dashboard", [
    h2("6.1 Attack execution and evidence"),
    p("P2 prepared a 101-word password list ending with the planted lab password `soleil1` and ran the identical Hydra command for each scenario, with `time` capturing wall-clock duration. A helper, `scripts/attack_scenario.sh`, runs the attack and saves its output to `logs/attack_<scenario>.txt`. Scenario A produced the positive control (password found); B1 and B2 produced the negative controls (no valid password). P2's observations are recorded in `docs/P2_ATTACK_NOTES.md`."),
    h2("6.2 Live dashboard"),
    p("The dashboard (`dashboard/index.html`, `app.js`, `style.css`) is a lightweight HTML/JavaScript front end with no build step, served with `python3 -m http.server 8080 -d dashboard`. Its **API endpoint** input stores the backend base URL in `localStorage` and polls four read endpoints every 3 seconds:"),
    bullets([
        "KPI cards: failed logins, successful logins, active bans and attacker IP count, plus a colour-coded status pill (alert vs. protected).",
        "`GET /stats/top-ips` — bar chart of the busiest attacking IPs.",
        "`GET /stats/attempts-over-time` — attempts-per-minute timeline chart.",
        "`GET /stats/banned` — currently banned IPs with ban timestamps.",
        "`GET /events/recent` — live event feed including `lockout` and `ban` entries.",
    ]),
    p("`dashboard/events.sample.json` supports an offline 'mock' mode for UI development when the backend is not running. The dashboard has no API key: reading stats is open and CORS is enabled for the lab."),
])

sec("7", "Implementation — P3 Backend, Analysis and Alerts", [
    h2("7.1 FastAPI service and storage"),
    p("`backend/main.py` implements the agreed contract in `docs/API.md`. It uses Pydantic validation for incoming events (strict `type` literal, ISO-8601 timestamps with server-clock fallback) and constant-time API-key comparison via `secrets.compare_digest`; a missing or wrong key returns `401` before any validation. SQLite stores two tables: `events (id, type, ip, username, timestamp, host)` with an index on `(type, ip)`, and `alerts (ip, kind, timestamp)` with a primary key that ensures a threshold alert fires only once per IP. Each scenario uses its own database file (`events_A.db`, `events_B1.db`, `events_B2.db`), created and reset by `scripts/backend_scenario.sh`."),
    h2("7.2 API endpoints"),
    table(
        ["Endpoint", "Method", "Auth", "Purpose"],
        [
            ["/events", "POST", "`X-API-Key`", "Store one event; trigger ban alert on `ban`, threshold check on `failed_login`"],
            ["/stats/top-ips", "GET", "open", "Top 10 attacking IPs by failed logins"],
            ["/stats/attempts-over-time", "GET", "open", "Failed logins grouped per minute"],
            ["/stats/banned", "GET", "open", "IPs whose latest ban/unban event is a ban"],
            ["/events/recent", "GET", "open", "Last 30 events, newest first"],
            ["/stats/suspicious", "GET", "open", "IPs above failure or username-diversity thresholds"],
            ["/stats/summary", "GET", "open", "Event counts, attacker IP count, first/last attempt and duration"],
        ],
    ),
    h2("7.3 Analysis and alerting"),
    p("An IP is flagged as suspicious when it reaches `SUSPICIOUS_FAILS = 5` failed logins or `SUSPICIOUS_USERS = 3` distinct usernames (`many_failures`, `many_usernames`). This matters most in Scenario A: even though nothing blocks the attacker, the backend detects and reports the attack. When an IP is banned, `send_ban_alert()` builds a message containing the failed-login count and usernames tried. Notifications are sent via `smtplib.SMTP_SSL` to Gmail using an **app password** supplied through environment variables (`ALERT_EMAIL_FROM`, `ALERT_EMAIL_PASSWORD`, `ALERT_EMAIL_TO`), in a background daemon thread so P1's 3-second HTTP timeout is never exceeded. When email is not configured, alerts are printed to the backend console."),
    h2("7.4 Offline analysis and tests"),
    p("`scripts/analyse.sh` produces a text before/after report directly from a raw `auth.log` export, independent of the backend. It correctly expands rsyslog's `message repeated N times` lines (Hydra reuses SSH connections), extracts top IPs and usernames, counts successful logins, computes first/last attempt duration, and reports `pam_faillock` lockouts. The backend and analysis logic are covered by pytest tests in `tests/` (`test_backend.py`, `test_alerts.py`, `test_analyse.py`, `test_analysis.py`)."),
])

sec("8", "Results and Measurements", [
    p("All numbers below come from recorded evidence in the repository — raw exported authentication logs, `logs/banned.txt`, Hydra timing, and the FastAPI `/stats/summary` and `/stats/banned` responses. No values are estimated."),
    h2("8.1 Scenario A — unprotected (positive control)"),
    table(
        ["Metric", "Measured value", "Evidence"],
        [
            ["Hydra attempts / duration", "101 attempts in 101.35 s (user 0.35 s, sys 0.30 s)", "P2 `time hydra` run, 2026-12-16"],
            ["Password found", "Yes — `soleil1` for `utilisateur_faible`", "Hydra output and `Accepted password for` lines"],
            ["Raw `auth_scenario_A.log`", "117 failed lines, 2 accepted logins, 0 lockouts, 1 attacker IP (`100.111.216.88`), 93.66 s span", "`scripts/analyse.sh logs/auth_scenario_A.log`"],
            ["IP banned", "No", "fail2ban stopped; no ban in jail"],
            ["Backend verdict", "Suspicious IP detected and alerted, but not blocked", "`/stats/suspicious`, `many_failures`"],
        ],
    ),
    p("The raw log export contains 117 failed lines rather than 101 because it also captures P2's earlier connectivity and sanity-check attempts; the 101-attempt / 101.35 s figure is the timed Hydra run itself."),
    h2("8.2 Scenario B1 — PAM account lockout only"),
    table(
        ["Metric", "Measured value", "Evidence"],
        [
            ["Protection active", "`pam_faillock deny = 3`, `unlock_time = 120`; fail2ban inactive", "`scripts/demo_scenario.sh B1`"],
            ["Account lockout", "Yes — `pam_faillock(sshd:auth): Consecutive login failures for user utilisateur_faible account temporarily locked` after 3 failures", "`auth_scenario_B.log` and `faillock --user utilisateur_faible`"],
            ["Password found", "No", "Hydra B1 output; 0 `Accepted password` lines"],
            ["Attacker IP banned", "No — by design for B1", "fail2ban inactive; `/stats/banned` empty"],
            ["Interpretation", "Account-level protection works without IP blocking", "P1 verification and P3-backed B1 demo run"],
        ],
    ),
    h2("8.3 Scenario B2 — PAM + fail2ban (full protection)"),
    table(
        ["Metric", "Measured value", "Evidence"],
        [
            ["Protection active", "`deny = 3` + `[sshd] maxretry = 3, findtime = 60, bantime = 600`", "`config/faillock.conf`, `config/jail.local`"],
            ["Raw `auth_scenario_B.log`", "10 failed lines, 0 accepted, 1 `pam_faillock` lockout, 1 attacking IP", "`scripts/analyse.sh logs/auth_scenario_B.log`"],
            ["fail2ban jail status", "`Currently banned: 1`, `Total banned: 2`, `Banned IP list: 100.111.216.88`", "`logs/banned.txt` (`fail2ban-client status sshd`)"],
            ["Firewall enforcement", "`table inet f2b-table` → `f2b-chain` rejects `tcp dport 22 ip saddr @addr-set-sshd`", "`nft list ruleset` in `logs/banned.txt`"],
            ["Clean live backend proof", "`16:32:19`–`16:32:23` (4 s): `failed_login: 6`, `successful_login: 0`, `ban: 1`, `unban: 0`, `lockout: 0`, `attacker_ips: 1`, `active_bans: 1`; `/stats/banned` = `[{\"ip\":\"100.111.216.88\"}]`", "`/stats/summary` and `/stats/banned` from the live FastAPI backend"],
            ["Password found", "No — Hydra found 0 valid passwords", "Hydra B2 output"],
            ["Dashboard status", "Green 'protected' status with active ban visible", "Live dashboard screenshot / demo"],
        ],
    ),
    h2("8.4 Consolidated before/after comparison"),
    table(
        ["Metric", "A — Unprotected", "B1 — PAM lockout", "B2 — PAM + fail2ban"],
        [
            ["Active defences", "None", "faillock (3 tries)", "faillock + fail2ban (3 tries / 10 min)"],
            ["Password found", "Yes (`soleil1`)", "No", "No"],
            ["Successful logins", "1 (Hydra) / 2 in raw log", "0", "0"],
            ["Account lockout", "0", "Yes (after 3 failures)", "Yes (1 in exported B log)"],
            ["Attacker IP banned", "No", "No", "Yes (`100.111.216.88`)"],
            ["Time to stop", "Not stopped (101.35 s to success)", "After 3 failures", "4 s in clean live run (≈96% shorter than A)"],
            ["Final verdict", "Compromised", "Account protected", "Fully protected"],
        ],
    ),
    h2("8.5 Evidence provenance and reproducibility note"),
    table(
        ["Claim", "Source in repository"],
        [
            ["Scenario A attempt count, success, duration", "`logs/auth_scenario_A.log`, `docs/P2_ATTACK_NOTES.md`, `README.md`"],
            ["Scenario B lockout and ban", "`logs/auth_scenario_B.log`, `logs/banned.txt`"],
            ["Live backend counts", "FastAPI `/stats/summary` and `/stats/banned` (one SQLite DB per scenario)"],
            ["Exact configurations", "`config/*.conf`, `config/event-shipper.service`"],
            ["Reproduction steps", "`docs/DEMO_RUNBOOK.md`, `scripts/*_scenario.sh`"],
        ],
    ),
    p("The clean 4-second B2 backend measurement was captured while the identical `backend/main.py` code ran locally on P1's VM as a safe fallback; P3's backend was later brought online at `100.111.154.49:8000` and verified reachable (`docs:200`, clean `/stats/summary`), after which P1's `event-shipper` and fail2ban action were pointed to it. Running the same backend binary on either host produces the same event schema and statistics."),
])

sec("9", "Security Analysis, Limitations and Future Work", [
    h2("9.1 Why both layers are needed"),
    table(
        ["Layer", "Protects", "Strength", "Blind spot"],
        [
            ["PAM `pam_faillock`", "The account", "Independent of source IP: also limits guesses spread over many IPs", "An attacker can keep connecting, try other usernames, or deliberately lock out a legitimate user (DoS)"],
            ["fail2ban + nftables", "The server / IP boundary", "Cheap, blocks a loud single-source attacker for every username", "Cannot correlate a distributed attack across many IPs; attacker can wait out the 600 s ban"],
            ["SSH hardening", "The attack surface", "`MaxAuthTries 3`, `LoginGraceTime 20`, `PermitRootLogin no` limit guesses per connection and remove direct root login", "Does not replace lockout or IP banning"],
            ["Backend + alerts", "Visibility and response", "Records evidence and alerts even in Scenario A where no blocking is configured", "Detection is post-facto unless paired with enforcement"],
        ],
    ),
    p("Together, fail2ban stops the high-volume single-source attack early while PAM caps guesses against any individual account. The backend closes the visibility gap: Scenario A is still detected and alerted even though the server is unprotected."),
    h2("9.2 Limitations and future improvements"),
    bullets([
        "Password authentication remains enabled on purpose for the lab demo; in production, switch to SSH keys and set `PasswordAuthentication no` / `KbdInteractiveAuthentication no`.",
        "Ban duration is 600 s and `findtime` is 60 s; production deployments often use progressive ban times and longer recidive jails.",
        "A single attacker IP was tested. Distributed brute-force attacks would need cross-IP correlation in `/stats/suspicious` or a shared blocklist.",
        "SQLite is appropriate for a single-host lab; a larger deployment would use PostgreSQL and retention policies.",
        "Tailscale DERP relay latency lowers attempts-per-minute compared with a LAN; this does not affect the protection verdict.",
        "Email alerts require a Gmail app password in environment variables; without it the backend logs alerts to the console.",
    ]),
])

sec("10", "Reproduction and Live Demo Runbook", [
    p("The full procedure is documented in `docs/DEMO_RUNBOOK.md`. Each scenario takes exactly one command per machine, in this order:"),
    code("""
# 1. Backend host (P3) — fresh database for the chosen scenario (A, B1 or B2)
export API_KEY='<shared secret>'          # never commit this value
bash scripts/backend_scenario.sh B2 --reset

# 2. Target (P1, Ubuntu) — put the server into the matching protection state
cd /media/sf_shared/ssh-bruteforce-defense-lab
sudo ATTACKER_IP=100.111.216.88 bash scripts/demo_scenario.sh B2

# 3. Attacker (P2, Kali) — run the attack and save the output
bash scripts/attack_scenario.sh B2
"""),
    p("Before the demo, P1 points `/opt/bruteforce/backend.env` at the backend (`API_URL=http://100.111.154.49:8000/events` and the matching `API_KEY`) and restarts `event-shipper fail2ban`. In the browser dashboard, set **API endpoint** to `http://100.111.154.49:8000`; it then refreshes every 3 seconds. To revisit earlier results without re-attacking, restart the backend with `bash scripts/backend_scenario.sh A` (or `B1`, `B2`) — `--reset` only deletes that scenario's own database file."),
    h2("10.1 Troubleshooting notes from the lab"),
    bullets([
        "Shared-folder CRLF endings: when running `.sh` scripts from a Windows shared folder on Ubuntu, bash may report `set: pipefail: invalid option name`. Fix with `sed -i 's/\\r$//' scripts/*.sh` or run a cleaned copy in `/tmp`.",
        "Tailscale reachability: prefer the `100.x.x.x` Tailscale address rather than a LAN IP; verify with `tailscale ping <IP>` and `curl http://<IP>:8000/docs` (expect `200`).",
        "Port / binding: uvicorn must run with `--host 0.0.0.0 --port 8000` and UDP/TCP 8000 must be allowed by the host firewall (`sudo ufw allow 8000/tcp`).",
        "API key mismatch returns `401 bad api key`; the value in `/opt/bruteforce/backend.env` must exactly match the backend's `API_KEY`.",
        "Safe fallback: if P3's backend is unavailable, run the same `backend_scenario.sh` on P1's VM and use `API_URL=http://127.0.0.1:8000/events` with the local key. No code changes are required.",
        "The correct fail2ban jail name is `sshd` (`sudo fail2ban-client status sshd`), not `ssh`.",
    ]),
])

sec("11", "Verification, Tests and Repository Integrity", [
    bullets([
        "Automated tests: `pytest` suite in `tests/` covering event validation, API-key enforcement, statistics endpoints, alert generation and `analyse.sh` log parsing.",
        "Shell scripts syntax-checked with `bash -n`; scenario scripts verified live on the target VM and backend host.",
        "End-to-end live chain verified: P2 Hydra → P1 target → `event_shipper.py` / `send_event.py` → FastAPI on Tailscale → dashboard auto-refresh (3 s), with `docs:200` and `{\"ok\":true}` on `POST /events`.",
        "Git: clean repository on `main` and `master` at commit `fc28a92`; `.gitignore` excludes `*.db`, `.env`, `*.key` and virtual environments — no real secret or database file is committed.",
        "Documentation: `README.md`, `PROJECT_IDEA_AND_ROLES.md`, the three `ROLE_P*.md` guides, `docs/API.md`, `docs/DEMO_RUNBOOK.md` and `docs/P2_ATTACK_NOTES.md`.",
    ]),
    p("Repository: " + REPO + " (branch `main`, commit `" + COMMIT + "`)."),
])

sec("12", "Conclusion and Individual Contributions", [
    p("The lab met every objective. We demonstrated a real compromise on an unprotected SSH server, then showed two complementary defences that stop the same attack at different layers, with quantitative evidence from both raw system logs and a structured event backend. The live dashboard and background email alerts make the protection visible and verifiable in seconds, and the one-command scripts make the whole experiment reproducible by the teacher."),
    table(
        ["Member", "Contribution demonstrated"],
        [
            ["P1 — Defender & Event Sender", "Configured PAM faillock, fail2ban jail and custom notification action, SSH hardening, `event_shipper.py` systemd service, `send_event.py`, exported scenario logs and one-command scenario control; integrated backend wiring and Tailscale testing."],
            ["P2 — Attacker & Dashboard", "Built the 101-entry wordlist and executed timed Hydra scenarios A/B1/B2, recorded attempt counts, durations and screenshots; designed and implemented the live HTML/JS dashboard polling the agreed API."],
            ["P3 — Backend & Docs", "Implemented the FastAPI + SQLite backend with API-key authentication, statistics and suspicious-IP endpoints, background SMTP alerts, `analyse.sh`, the API contract, pytest tests, README and demo documentation."],
        ],
    ),
])

sec("A", "Appendix A — Reference Configuration Files", [
    h2("A.1 PAM account lockout — config/faillock.conf"),
    code("""
deny = 3
unlock_time = 120
fail_interval = 900
"""),
    h2("A.2 fail2ban jail — config/jail.local"),
    code("""
[sshd]
enabled  = true
maxretry = 3
findtime = 60
bantime  = 600
ignoreip = 127.0.0.1/8
action   = %(action_)s
           notify_backend
"""),
    h2("A.3 fail2ban backend action — config/notify_backend.conf"),
    code("""
[Definition]
actionstart =
actionstop  =
actioncheck  =
actionban   = /usr/bin/python3 /opt/bruteforce/send_event.py ban <ip>
actionunban = /usr/bin/python3 /opt/bruteforce/send_event.py unban <ip>
"""),
    h2("A.4 SSH hardening — config/hardening.conf"),
    code("""
MaxAuthTries 3
LoginGraceTime 20
PermitRootLogin no
PasswordAuthentication yes
"""),
    h2("A.5 Event shipper systemd unit — config/event-shipper.service"),
    code("""
[Unit]
Description=Send SSH auth events to the backend
After=network-online.target ssh.service rsyslog.service

[Service]
EnvironmentFile=/opt/bruteforce/backend.env
ExecStart=/usr/bin/python3 /opt/bruteforce/event_shipper.py
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
"""),
])

sec("B", "Appendix B — Event Format and Evidence Inventory", [
    h2("B.1 Event JSON sent by P1 to POST /events"),
    code("""
{
  "type": "failed_login",
  "ip": "100.111.216.88",
  "username": "utilisateur_faible",
  "timestamp": "2026-12-15T10:32:05",
  "host": "target-server"
}
"""),
    p("Allowed `type` values: `failed_login`, `successful_login`, `ban`, `unban`, `lockout`. `ip`, `username`, `timestamp` and `host` may be empty/omitted; the backend fills the timestamp from its own clock when missing. Response `200 {\"ok\": true}` means stored; `401 {\"detail\": \"bad api key\"}` means the `X-API-Key` header is missing or wrong; `422` means an invalid event type or timestamp."),
    h2("B.2 Repository layout and key evidence"),
    table(
        ["Path", "Contents"],
        [
            ["`backend/main.py`", "FastAPI application: ingestion, SQLite storage, analysis, stats and alerts"],
            ["`dashboard/`", "Live dashboard (`index.html`, `app.js`, `style.css`, `events.sample.json`)"],
            ["`config/`", "Reference copies of faillock, fail2ban, SSH hardening, action and systemd unit"],
            ["`scripts/`", "Setup, scenario control, event shippers, analysis and demo helpers"],
            ["`logs/`", "`auth_scenario_A.log`, `auth_scenario_B.log`, `banned.txt`"],
            ["`docs/`", "`API.md`, `DEMO_RUNBOOK.md`, `P2_ATTACK_NOTES.md`"],
            ["`tests/`", "pytest backend, alert and analysis tests"],
            ["`report/`", "This final report (Word, PDF, LaTeX, HTML and architecture figure)"],
        ],
    ),
])

# ---------------------------------------------------------------------------
# Inline formatting helper: **bold** and `code`
# ---------------------------------------------------------------------------

INLINE = re.compile(r"(\*\*[^*]+\*\*|`[^`]+`)")


def inline_parts(text: str):
    for piece in INLINE.split(text):
        if not piece:
            continue
        if piece.startswith("**") and piece.endswith("**"):
            yield ("bold", piece[2:-2])
        elif piece.startswith("`") and piece.endswith("`"):
            yield ("code", piece[1:-1])
        else:
            yield ("text", piece)


def tex_escape(text: str) -> str:
    out = []
    for kind, val in inline_parts(text):
        v = (val.replace("\\", r"\textbackslash{}")
                .replace("&", r"\&").replace("%", r"\%")
                .replace("$", r"\$").replace("#", r"\#")
                .replace("_", r"\_").replace("{", r"\{").replace("}", r"\}")
                .replace("~", r"\textasciitilde{}").replace("^", r"\textasciicircum{}"))
        if kind == "bold":
            out.append(r"\textbf{" + v + "}")
        elif kind == "code":
            out.append(r"\texttt{" + v + "}")
        else:
            out.append(v)
    return "".join(out)


# ---------------------------------------------------------------------------
# Word (.docx) renderer
# ---------------------------------------------------------------------------

def shade(cell, fill: str):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def set_cell_border(cell, **edges):
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_borders = tc_pr.first_child_found_in("w:tcBorders")
    if tc_borders is None:
        tc_borders = OxmlElement("w:tcBorders")
        tc_pr.append(tc_borders)
    for edge, spec in edges.items():
        el = tc_borders.find(qn(f"w:{edge}"))
        if el is None:
            el = OxmlElement(f"w:{edge}")
            tc_borders.append(el)
        for k, v in spec.items():
            el.set(qn(f"w:{k}"), str(v))


def set_cell_margins(cell, top=80, start=110, bottom=80, end=110):
    tc_pr = cell._tc.get_or_add_tcPr()
    mar = OxmlElement("w:tcMar")
    for side, val in [("top", top), ("start", start), ("bottom", bottom), ("end", end)]:
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        mar.append(node)
    tc_pr.append(mar)


def add_field(paragraph, instruction: str):
    run = paragraph.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = f" {instruction} "
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    for el in (fld_begin, instr, fld_sep, fld_end):
        run._r.append(el)


def add_inline(paragraph, text: str, base_size=10.5, base_color="1E293B"):
    for kind, val in inline_parts(text):
        run = paragraph.add_run(val)
        run.font.name = "Consolas" if kind == "code" else "Times New Roman"
        run.font.size = Pt(base_size - 0.7 if kind == "code" else base_size)
        if kind == "bold":
            run.bold = True
        if kind == "code":
            run.font.color.rgb = RGBColor.from_string("9C2B2B")
        else:
            run.font.color.rgb = RGBColor.from_string(base_color)


def build_docx(out_path: Path):
    doc = Document()
    section = doc.sections[0]
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.1)
    section.bottom_margin = Cm(2.0)
    section.left_margin = Cm(2.1)
    section.right_margin = Cm(2.1)
    section.header_distance = Cm(1.0)
    section.footer_distance = Cm(1.0)
    section.different_first_page_header_footer = True

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(10.5)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.15

    # Header / footer
    hdr = section.header.paragraphs[0]
    hdr.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r = hdr.add_run("SSH Brute-Force Defense Lab  |  Final Technical Report")
    r.font.name = "Calibri"
    r.font.size = Pt(8.5)
    r.font.color.rgb = RGBColor.from_string(MUTED)
    p_pr = hdr._p.get_or_add_pPr()
    pbdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "4")
    bottom.set(qn("w:color"), BORDER)
    pbdr.append(bottom)
    p_pr.append(pbdr)

    ftr = section.footer.paragraphs[0]
    ftr.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = ftr.add_run("P1 · P2 · P3   |   " + REPO + "   |   Page ")
    r.font.name = "Calibri"
    r.font.size = Pt(8.5)
    r.font.color.rgb = RGBColor.from_string(MUTED)
    add_field(ftr, "PAGE")

    # Cover page
    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(90)
    r = sp.add_run("LINUX SYSTEM ADMINISTRATION  ·  PROJECT 8")
    r.font.name = "Calibri"
    r.font.size = Pt(10)
    r.bold = True
    r.font.color.rgb = RGBColor.from_string(BLUE)

    tp = doc.add_paragraph()
    tp.paragraph_format.space_before = Pt(18)
    tp.paragraph_format.space_after = Pt(10)
    r = tp.add_run(TITLE)
    r.font.name = "Georgia"
    r.font.size = Pt(27)
    r.bold = True
    r.font.color.rgb = RGBColor.from_string(NAVY)

    stp = doc.add_paragraph()
    stp.paragraph_format.space_after = Pt(36)
    r = stp.add_run(SUBTITLE)
    r.font.name = "Calibri"
    r.font.size = Pt(13)
    r.font.color.rgb = RGBColor.from_string(MUTED)

    # Cover accent rule
    rule = doc.add_paragraph()
    rule.paragraph_format.space_after = Pt(34)
    p_pr = rule._p.get_or_add_pPr()
    pbdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "18")
    bottom.set(qn("w:color"), BLUE)
    pbdr.append(bottom)
    p_pr.append(pbdr)

    cover_tbl = doc.add_table(rows=4, cols=2)
    cover_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    cover_data = [
        ("Team", "P1 — Defender & Event Sender\nP2 — Attacker & Dashboard\nP3 — Backend & Documentation"),
        ("Submission", "Final technical report (all three roles)"),
        ("Repository", REPO + "\nbranch main, commit " + COMMIT),
        ("Date", "December 2026"),
    ]
    for i, (k, v) in enumerate(cover_data):
        c0, c1 = cover_tbl.rows[i].cells
        c0.width = Cm(4.0)
        c1.width = Cm(12.5)
        shade(c0, LIGHT)
        set_cell_margins(c0, 120, 140, 120, 140)
        set_cell_margins(c1, 120, 140, 120, 140)
        set_cell_border(c0, bottom={"val": "single", "sz": "4", "color": BORDER})
        set_cell_border(c1, bottom={"val": "single", "sz": "4", "color": BORDER})
        for cell, txt, bold in [(c0, k, True), (c1, v, False)]:
            para = cell.paragraphs[0]
            para.paragraph_format.space_after = Pt(0)
            run = para.add_run(txt)
            run.font.name = "Calibri"
            run.font.size = Pt(10.5)
            run.bold = bold
            run.font.color.rgb = RGBColor.from_string(NAVY if bold else "1E293B")

    note = doc.add_paragraph()
    note.paragraph_format.space_before = Pt(70)
    r = note.add_run("Prepared for course submission · All experiments conducted only on the team's own lab virtual machines.")
    r.font.name = "Calibri"
    r.font.size = Pt(9)
    r.italic = True
    r.font.color.rgb = RGBColor.from_string(MUTED)

    doc.add_page_break()

    # Table of contents (static, reliable in all viewers)
    toc_h = doc.add_paragraph()
    toc_h.paragraph_format.space_after = Pt(14)
    r = toc_h.add_run("Contents")
    r.font.name = "Georgia"
    r.font.size = Pt(18)
    r.bold = True
    r.font.color.rgb = RGBColor.from_string(NAVY)

    toc = doc.add_table(rows=len(SECTIONS), cols=2)
    for i, s in enumerate(SECTIONS):
        c0, c1 = toc.rows[i].cells
        c0.width = Cm(1.4)
        c1.width = Cm(15.0)
        set_cell_margins(c0, 55, 60, 55, 60)
        set_cell_margins(c1, 55, 60, 55, 60)
        set_cell_border(c0, bottom={"val": "single", "sz": "2", "color": "E2E8F0"})
        set_cell_border(c1, bottom={"val": "single", "sz": "2", "color": "E2E8F0"})
        for cell, txt, bold, col in [
            (c0, s["num"] + ".", True, BLUE),
            (c1, s["title"], False, "1E293B"),
        ]:
            para = cell.paragraphs[0]
            para.paragraph_format.space_after = Pt(0)
            run = para.add_run(txt)
            run.font.name = "Calibri"
            run.font.size = Pt(10.5)
            run.bold = bold
            run.font.color.rgb = RGBColor.from_string(col)

    doc.add_page_break()

    # Body
    for s in SECTIONS:
        hp = doc.add_paragraph()
        hp.paragraph_format.space_before = Pt(6)
        hp.paragraph_format.space_after = Pt(10)
        hp.paragraph_format.keep_with_next = True
        r = hp.add_run(s["num"] + ".  " + s["title"])
        r.font.name = "Georgia"
        r.font.size = Pt(15)
        r.bold = True
        r.font.color.rgb = RGBColor.from_string(NAVY)
        p_pr = hp._p.get_or_add_pPr()
        pbdr = OxmlElement("w:pBdr")
        bottom = OxmlElement("w:bottom")
        bottom.set(qn("w:val"), "single")
        bottom.set(qn("w:sz"), "8")
        bottom.set(qn("w:color"), BLUE)
        pbdr.append(bottom)
        p_pr.append(pbdr)

        for block in s["blocks"]:
            kind, val = block
            if kind == "h2":
                q = doc.add_paragraph()
                q.paragraph_format.space_before = Pt(11)
                q.paragraph_format.space_after = Pt(5)
                q.paragraph_format.keep_with_next = True
                r = q.add_run(val)
                r.font.name = "Georgia"
                r.font.size = Pt(12)
                r.bold = True
                r.font.color.rgb = RGBColor.from_string(BLUE)
            elif kind == "p":
                q = doc.add_paragraph()
                q.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
                add_inline(q, val)
            elif kind in ("bullets", "numbered"):
                for item in val:
                    q = doc.add_paragraph(style="List Bullet" if kind == "bullets" else "List Number")
                    q.paragraph_format.space_after = Pt(3)
                    add_inline(q, item, base_size=10)
            elif kind == "callout":
                t = doc.add_table(rows=1, cols=1)
                t.alignment = WD_TABLE_ALIGNMENT.CENTER
                cell = t.rows[0].cells[0]
                cell.width = Cm(16.8)
                shade(cell, "EAF2FA")
                set_cell_margins(cell, 120, 180, 120, 160)
                set_cell_border(cell, left={"val": "single", "sz": "24", "color": BLUE},
                                top={"val": "single", "sz": "4", "color": "D5E4F2"},
                                bottom={"val": "single", "sz": "4", "color": "D5E4F2"},
                                right={"val": "single", "sz": "4", "color": "D5E4F2"})
                cp = cell.paragraphs[0]
                cp.paragraph_format.space_after = Pt(0)
                add_inline(cp, val, base_size=10)
                doc.add_paragraph().paragraph_format.space_after = Pt(2)
            elif kind == "code":
                t = doc.add_table(rows=1, cols=1)
                t.alignment = WD_TABLE_ALIGNMENT.CENTER
                cell = t.rows[0].cells[0]
                cell.width = Cm(16.8)
                shade(cell, LIGHT)
                set_cell_margins(cell, 110, 150, 110, 150)
                set_cell_border(cell, left={"val": "single", "sz": "18", "color": NAVY},
                                top={"val": "single", "sz": "4", "color": BORDER},
                                bottom={"val": "single", "sz": "4", "color": BORDER},
                                right={"val": "single", "sz": "4", "color": BORDER})
                for j, line in enumerate(val.split("\n")):
                    cp = cell.paragraphs[0] if j == 0 else cell.add_paragraph()
                    cp.paragraph_format.space_after = Pt(0)
                    cp.paragraph_format.line_spacing = 1.05
                    r = cp.add_run(line if line else " ")
                    r.font.name = "Consolas"
                    r.font.size = Pt(8.3)
                    r.font.color.rgb = RGBColor.from_string("1E293B")
                doc.add_paragraph().paragraph_format.space_after = Pt(2)
            elif kind == "table":
                headers, rows = val["headers"], val["rows"]
                t = doc.add_table(rows=1 + len(rows), cols=len(headers))
                t.alignment = WD_TABLE_ALIGNMENT.CENTER
                t.autofit = False
                for j, text in enumerate(headers):
                    cell = t.rows[0].cells[j]
                    shade(cell, NAVY)
                    set_cell_margins(cell, 90, 100, 90, 100)
                    cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
                    para = cell.paragraphs[0]
                    para.paragraph_format.space_after = Pt(0)
                    r = para.add_run(text)
                    r.font.name = "Calibri"
                    r.font.size = Pt(9.5)
                    r.bold = True
                    r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
                for i, row in enumerate(rows):
                    for j, text in enumerate(row):
                        cell = t.rows[i + 1].cells[j]
                        if i % 2 == 1:
                            shade(cell, "F7F9FC")
                        set_cell_margins(cell, 75, 100, 75, 100)
                        cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
                        set_cell_border(cell, bottom={"val": "single", "sz": "4", "color": "DCE4EE"})
                        para = cell.paragraphs[0]
                        para.paragraph_format.space_after = Pt(0)
                        para.paragraph_format.line_spacing = 1.08
                        add_inline(para, text, base_size=9.2)
                doc.add_paragraph().paragraph_format.space_after = Pt(3)
            elif kind == "figure":
                img_path, caption = val
                full = HERE / img_path
                if full.exists():
                    fp = doc.add_paragraph()
                    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    fp.paragraph_format.space_before = Pt(4)
                    fp.paragraph_format.space_after = Pt(2)
                    fp.add_run().add_picture(str(full), width=Cm(16.6))
                cp = doc.add_paragraph()
                cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
                cp.paragraph_format.space_after = Pt(10)
                r = cp.add_run(caption)
                r.font.name = "Calibri"
                r.font.size = Pt(9)
                r.italic = True
                r.font.color.rgb = RGBColor.from_string(MUTED)

    doc.save(str(out_path))


# ---------------------------------------------------------------------------
# HTML renderer (print-ready, converted to PDF by Chrome headless)
# ---------------------------------------------------------------------------

def html_inline(text: str) -> str:
    out = []
    for kind, val in inline_parts(text):
        v = html.escape(val)
        if kind == "bold":
            out.append("<strong>" + v + "</strong>")
        elif kind == "code":
            out.append("<code>" + v + "</code>")
        else:
            out.append(v)
    return "".join(out)


def build_html(out_path: Path):
    css = """
    @page { size: A4; margin: 20mm 18mm 18mm 18mm;
      @top-right { content: "SSH Brute-Force Defense Lab  |  Final Technical Report";
                   font-family: Calibri, Arial, sans-serif; font-size: 8pt; color: #5A6B7C;
                   border-bottom: 0.5pt solid #C9D3DF; padding-bottom: 4mm; }
      @bottom-center { content: "P1 · P2 · P3  |  Page " counter(page);
                       font-family: Calibri, Arial, sans-serif; font-size: 8pt; color: #5A6B7C; }
    }
    @page :first { @top-right { content: none; border: none; } @bottom-center { content: none; } }
    * { box-sizing: border-box; }
    body { font-family: "Times New Roman", Georgia, serif; font-size: 10.5pt; line-height: 1.42;
           color: #1E293B; margin: 0; }
    h1 { font-family: Georgia, serif; font-size: 15pt; color: #1F3864;
         border-bottom: 1.6pt solid #2E86C1; padding-bottom: 3pt; margin: 18pt 0 9pt;
         break-after: avoid; page-break-after: avoid; }
    h2 { font-family: Georgia, serif; font-size: 12pt; color: #2E86C1;
         margin: 13pt 0 5pt; break-after: avoid; page-break-after: avoid; }
    p { text-align: justify; margin: 0 0 7pt; }
    strong { color: #0F172A; }
    code { font-family: Consolas, "Courier New", monospace; font-size: 9pt; color: #9C2B2B;
           background: #F1F5F9; padding: 0 2pt; border-radius: 2pt; }
    ul, ol { margin: 0 0 8pt; padding-left: 18pt; }
    li { margin-bottom: 3pt; }
    table { width: 100%; border-collapse: collapse; margin: 6pt 0 10pt; font-size: 9.2pt;
            font-family: Calibri, Arial, sans-serif; }
    th { background: #1F3864; color: white; text-align: left; font-weight: 700;
         padding: 6pt 7pt; border: 0.4pt solid #1F3864; }
    td { padding: 5.5pt 7pt; border-bottom: 0.4pt solid #DCE4EE; vertical-align: top; }
    tr:nth-child(even) td { background: #F7F9FC; }
    .callout { background: #EAF2FA; border-left: 3pt solid #2E86C1; border-top: 0.4pt solid #D5E4F2;
               border-bottom: 0.4pt solid #D5E4F2; border-right: 0.4pt solid #D5E4F2;
               padding: 8pt 11pt; margin: 9pt 0 11pt; font-size: 10pt; }
    pre { background: #F4F6F8; border-left: 2.5pt solid #1F3864; border: 0.4pt solid #C9D3DF;
          border-left: 2.5pt solid #1F3864; padding: 8pt 10pt; margin: 8pt 0 10pt;
          font-family: Consolas, "Courier New", monospace; font-size: 8.3pt; line-height: 1.32;
          white-space: pre-wrap; overflow-wrap: anywhere; break-inside: avoid; }
    pre code { background: none; color: #1E293B; padding: 0; font-size: inherit; }
    figure { margin: 10pt 0 12pt; text-align: center; break-inside: avoid; }
    figure img { width: 100%; max-width: 100%; border: 0.4pt solid #DCE4EE; }
    figcaption { font-family: Calibri, Arial, sans-serif; font-size: 8.8pt; font-style: italic;
                 color: #5A6B7C; margin-top: 4pt; }
    .cover { page-break-after: always; padding-top: 60pt; }
    .kicker { font-family: Calibri, Arial, sans-serif; font-size: 10pt; font-weight: 700;
              letter-spacing: 1.2pt; color: #2E86C1; }
    .cover h1 { font-size: 27pt; line-height: 1.18; border: none; margin: 22pt 0 10pt; }
    .subtitle { font-family: Calibri, Arial, sans-serif; font-size: 13pt; color: #5A6B7C; margin: 0 0 32pt; }
    .rule { border-top: 3pt solid #2E86C1; width: 100%; margin-bottom: 30pt; }
    .cover-table { width: 100%; }
    .cover-table td { border-bottom: 0.4pt solid #C9D3DF; padding: 9pt 10pt; font-size: 10.5pt; }
    .cover-table td:first-child { width: 25%; background: #F4F6F8; font-weight: 700; color: #1F3864; }
    .cover-note { font-family: Calibri, Arial, sans-serif; font-size: 9pt; font-style: italic;
                  color: #5A6B7C; margin-top: 65pt; }
    .toc { page-break-after: always; }
    .toc h1 { border: none; font-size: 18pt; margin-bottom: 14pt; }
    .toc table { font-size: 10.5pt; }
    .toc td { border-bottom: 0.4pt solid #E2E8F0; }
    .toc td:first-child { width: 35pt; color: #2E86C1; font-weight: 700; }
    """

    parts = ["<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><title>",
             html.escape(TITLE), "</title><style>", css, "</style></head><body>"]

    parts.append(f"""
    <section class="cover">
      <div class="kicker">LINUX SYSTEM ADMINISTRATION · PROJECT 8</div>
      <h1>{html.escape(TITLE)}</h1>
      <div class="subtitle">{html.escape(SUBTITLE)}</div>
      <div class="rule"></div>
      <table class="cover-table">
        <tr><td>Team</td><td>P1 — Defender &amp; Event Sender<br>P2 — Attacker &amp; Dashboard<br>P3 — Backend &amp; Documentation</td></tr>
        <tr><td>Submission</td><td>Final technical report (all three roles)</td></tr>
        <tr><td>Repository</td><td>{html.escape(REPO)}<br>branch main, commit {COMMIT}</td></tr>
        <tr><td>Date</td><td>December 2026</td></tr>
      </table>
      <div class="cover-note">Prepared for course submission · All experiments conducted only on the team's own lab virtual machines.</div>
    </section>
    """)

    parts.append("<section class='toc'><h1>Contents</h1><table>")
    for s in SECTIONS:
        parts.append(f"<tr><td>{s['num']}.</td><td>{html.escape(s['title'])}</td></tr>")
    parts.append("</table></section>")

    for s in SECTIONS:
        parts.append(f"<h1>{s['num']}. {html.escape(s['title'])}</h1>")
        for block in s["blocks"]:
            kind, val = block
            if kind == "h2":
                parts.append("<h2>" + html.escape(val) + "</h2>")
            elif kind == "p":
                parts.append("<p>" + html_inline(val) + "</p>")
            elif kind == "callout":
                parts.append("<div class='callout'>" + html_inline(val) + "</div>")
            elif kind == "bullets":
                parts.append("<ul>" + "".join("<li>" + html_inline(x) + "</li>" for x in val) + "</ul>")
            elif kind == "numbered":
                parts.append("<ol>" + "".join("<li>" + html_inline(x) + "</li>" for x in val) + "</ol>")
            elif kind == "code":
                parts.append("<pre><code>" + html.escape(val) + "</code></pre>")
            elif kind == "table":
                parts.append("<table><thead><tr>" +
                             "".join("<th>" + html_inline(x) + "</th>" for x in val["headers"]) +
                             "</tr></thead><tbody>")
                for row in val["rows"]:
                    parts.append("<tr>" + "".join("<td>" + html_inline(x) + "</td>" for x in row) + "</tr>")
                parts.append("</tbody></table>")
            elif kind == "figure":
                img_path, caption = val
                parts.append(f"<figure><img src='{html.escape(img_path)}' alt='Architecture diagram'>"
                             f"<figcaption>{html.escape(caption)}</figcaption></figure>")
    parts.append("</body></html>")
    out_path.write_text("\n".join(parts), encoding="utf-8")


# ---------------------------------------------------------------------------
# LaTeX renderer (Overleaf-ready)
# ---------------------------------------------------------------------------

def tex_table(headers, rows):
    n = len(headers)
    # Use fixed-width p columns so long cells wrap cleanly
    width = 16.2 / n
    col_spec = " ".join([f"p{{{width:.2f}cm}}"] * n)
    out = ["\\begin{table}[H]", "\\centering", "\\small",
           "\\begin{tabular}{|" + col_spec.replace(" ", "|") + "|}", "\\hline"]
    out.append(" & ".join(r"\textbf{" + tex_escape(x) + "}" for x in headers) + r" \\")
    out.append("\\hline")
    for row in rows:
        out.append(" & ".join(tex_escape(x) for x in row) + r" \\")
        out.append("\\hline")
    out += ["\\end{tabular}", "\\end{table}", ""]
    return "\n".join(out)


def render_tex_blocks(blocks):
    out = []
    for block in blocks:
        kind, val = block
        if kind == "h2":
            out.append("\\subsection*{" + tex_escape(val) + "}\n")
        elif kind == "p":
            out.append(tex_escape(val) + "\n")
        elif kind == "callout":
            out.append("\\begin{tcolorbox}[colback=blue!5!white,colframe=blue!60!black,"
                       "boxrule=0.6pt,left=2mm,right=2mm,top=1.5mm,bottom=1.5mm]")
            out.append(tex_escape(val))
            out.append("\\end{tcolorbox}\n")
        elif kind == "bullets":
            out.append("\\begin{itemize}")
            for x in val:
                out.append("  \\item " + tex_escape(x))
            out.append("\\end{itemize}\n")
        elif kind == "numbered":
            out.append("\\begin{enumerate}")
            for x in val:
                out.append("  \\item " + tex_escape(x))
            out.append("\\end{enumerate}\n")
        elif kind == "code":
            out.append("\\begin{lstlisting}")
            out.append(val)
            out.append("\\end{lstlisting}\n")
        elif kind == "table":
            out.append(tex_table(val["headers"], val["rows"]))
        elif kind == "figure":
            img_path, caption = val
            stem = Path(img_path).stem
            out.append("\\begin{figure}[H]\\centering")
            out.append(f"\\includegraphics[width=\\textwidth]{{{stem}}}")
            out.append("\\caption{" + tex_escape(caption) + "}")
            out.append("\\end{figure}\n")
    return "\n".join(out)


def build_tex(out_path: Path):
    preamble = r"""\documentclass[11pt,a4paper]{article}
\usepackage[utf8]{inputenc}
\usepackage[T1]{fontenc}
\usepackage{lmodern}
\usepackage[margin=2cm]{geometry}
\usepackage{hyperref}
\usepackage{float}
\usepackage{array}
\usepackage{enumitem}
\usepackage{tcolorbox}
\usepackage{listings}
\usepackage{xcolor}
\usepackage{fancyhdr}
\usepackage{graphicx}
\hypersetup{colorlinks=true,linkcolor=blue!60!black,urlcolor=blue!60!black}
\pagestyle{fancy}
\fancyhf{}
\rhead{SSH Brute-Force Defense Lab --- Final Technical Report}
\cfoot{P1 $\cdot$ P2 $\cdot$ P3 \quad---\quad Page \thepage}
\renewcommand{\headrulewidth}{0.4pt}
\setlength{\parskip}{6pt}
\setlength{\parindent}{0pt}
\lstset{basicstyle=\ttfamily\footnotesize,backgroundcolor=\color{gray!10},
  frame=single,framesep=6pt,breaklines=true,postbreak=\mbox{\textcolor{red}{$\hookrightarrow$}\space}}
\title{Brute-Force Attack Detection and Automatic Blocking on SSH}
\author{P1 --- Defender \& Event Sender \quad P2 --- Attacker \& Dashboard \quad P3 --- Backend \& Documentation}
\date{December 2026}
"""
    parts = [preamble, "\\begin{document}", "\\maketitle",
             "\\begin{tcolorbox}[colback=blue!5!white,colframe=blue!60!black,boxrule=0.6pt]",
             "\\textbf{Course:} Linux System Administration --- Mini Project (Project 8) \\\\[2pt]",
             "\\textbf{Repository:} \\url{https://github.com/haythamEzzahir/ssh-bruteforce-defense-lab} (branch \\texttt{main}, commit \\texttt{fc28a92}) \\\\[2pt]",
             "\\textbf{Ethics:} All attacks were run exclusively against the team's own lab virtual machines over a private Tailscale tailnet.",
             "\\end{tcolorbox}", "", "\\tableofcontents", "\\newpage", ""]

    for s in SECTIONS:
        if s["num"] == "A":
            parts.append("\\appendix")
        parts.append("\\section{" + tex_escape(s["title"]) + "}\n")
        parts.append(render_tex_blocks(s["blocks"]))
        parts.append("")
    parts.append("\\end{document}")
    out_path.write_text("\n".join(parts), encoding="utf-8")


if __name__ == "__main__":
    docx_out = HERE / "SSH_Defense_Lab_Final_Report.docx"
    html_out = HERE / "SSH_Defense_Lab_Final_Report.html"
    tex_out = HERE / "final_report.tex"
    build_docx(docx_out)
    build_html(html_out)
    build_tex(tex_out)
    for f in (docx_out, html_out, tex_out):
        print(f"{f.name}: {f.stat().st_size} bytes")
