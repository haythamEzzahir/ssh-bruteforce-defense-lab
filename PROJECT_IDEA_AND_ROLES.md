# Brute-Force Attack Detection and Blocking

*Linux System Administration mini project | Team of 3*

---

## The idea

Hackers often try to break into a server by guessing passwords again and again, thousands of times, using automatic tools. This is called a **brute-force attack**. SSH, the service used to log into Linux servers remotely, is one of their favorite targets.

In this project we build a complete **detection and response system** in a safe lab of our own:

1. An **unprotected** server is attacked, and we record what happens.
2. A **protected** server notices the attack and **blocks the attacker automatically**.
3. Every attack event is sent to a **Python backend (FastAPI)**, stored in a database, and shown on a **live dashboard**.
4. When an attacker is banned, the system sends an **email alert**.
5. We **prove the difference with numbers**, before and after protection.

**What we want to present at the end:**
*"We attacked our own server, detected the attack, blocked it automatically, got an email alert, watched it live on a dashboard, and measured how much the protection helped."*

> All attacks are done **only against our own lab machines**, never against any other system.

---

## How the system works

```
  Attacker VM  --- password guesses --->  Target server (SSH + fail2ban)
                                                   |
                                      failed logins and bans are
                                      sent as events (JSON)
                                                   v
                                          Python backend (FastAPI)
                                          (stores events, analyzes them,
                                           sends email alerts)
                                                   |
                                                   v
                                               Dashboard
```

Two scenarios are tested:

- **Scenario A (before):** the server has no protection. The attack runs freely.
- **Scenario B (after):** the server is protected. The attacker gets banned after a few failed tries, an email is sent, and the dashboard shows it.

---

## The final result we want

- A working lab with both machines
- Proof that the attack works on the unprotected server (Scenario A)
- Proof that the attacker is blocked on the protected server (Scenario B)
- A Python (FastAPI) backend that receives and analyzes the attack events
- A dashboard with top attacking IPs, attempts over time, and banned IPs
- An email alert when an IP is banned
- A before/after comparison table
- A clean GitHub repository and a short live demo

---

## The three roles

Each person owns one part. The parts depend on each other, so each role has something it **hands over** to the others.

### Role 1: Defender and event sender (protected server + connection to the backend)

**What you are building:** the target server, its protection, and the link that sends attack information to the backend.

**What you produce:**
- A Linux server with SSH and a test user account
- A protection setup that detects repeated failed logins and bans the attacker's IP automatically
- Stronger SSH settings (fewer allowed attempts, no direct root login)
- A small **Python script** or fail2ban action that **sends each failed login and each ban to the backend** as an event
- Exported log files from before and after protection
- The **GitHub repository setup** and the final README that assembles everyone's sections

**Why it matters:** this is the heart of the project. Without a server that blocks attackers and reports what it sees, the backend and the dashboard have nothing to show.

**What you hand to the others:**
- To the Attacker: a server ready to be attacked, unprotected first and protected second.
- To the Backend developer: a stream of attack and ban events in the agreed format.

---

### Role 2: Attacker and dashboard (attack scenarios + the visual dashboard)

**What you are building:** the attacks that create the evidence, and the dashboard that displays it.

**What you produce:**
- An attacker machine with a password-guessing tool and a wordlist
- The attack run against the unprotected server (Scenario A) and against the protected server (Scenario B)
- The numbers for both runs: attempts made, time taken, whether the password was found, whether the attacker was banned
- Screenshots of both attacks
- A **dashboard** (web page) that reads the backend API and shows: top attacking IPs, attempts over time, banned IPs, and a live list of recent events
  (a simple HTML page with a chart library, served by the Python app, is enough. A Python tool like Streamlit is also an option.)

**Why it matters:** the attacks prove the protection works, and the dashboard makes the result visible to the jury in seconds. This is also the most visual part of the project for your portfolio.

**What you hand to the others:**
- To the Backend developer: feedback on what data the dashboard needs from the API.
- To the whole team: the before/after numbers and screenshots used in the README and the demo.

---

### Role 3: Backend and alerts (Python API, database, email)

**What you are building:** the brain of the system.

**What you produce:**
- A **Python application using FastAPI** with a REST API that receives attack events from the server
- A **database** (SQLite is the simplest choice, PostgreSQL if you want more) that stores all events
- **Analysis logic**: count failed attempts per IP, detect an IP trying many different usernames, and flag suspicious IPs
- **API endpoints** that the dashboard uses (top IPs, attempts over time, banned IPs, recent events)
- **Email alerts** sent automatically from Python (using the built-in `smtplib`) when an IP is banned, and optionally when an IP crosses a suspicious threshold

**Why it matters:** this is the part that connects the project to backend development. It turns raw logs into structured data, analysis, and alerts, and it is the strongest line on a software engineer's CV.

**What you hand to the others:**
- To the Defender: the event format and the address of the API to send events to.
- To the Dashboard developer: the API endpoints and their response format.

---

## What the roles agree on first

Before building, the team agrees on three simple things so the parts fit together:

1. **The event format:** what information one event contains (type: failed login or ban, IP address, username, time).
2. **The API address:** where the Defender sends events and where the dashboard reads data.
3. **The test scenarios:** the test username, the wordlist, and the order of Scenario A then Scenario B.

---

## How the roles connect

```
Defender ---- events ----> Backend ----- data via API -----> Dashboard
   ^                          |                                  ^
   |                          +--> email alert on ban            |
   |                                                             |
   +--- protected server <---- attacks (Role 2) -----------------+
                                  and their numbers
```

- The **Defender** builds what gets attacked and protected, and reports every event.
- The **Backend developer** stores, analyzes, and alerts.
- The **Attacker and dashboard developer** creates the attacks and shows everything visually.

---

## Build order (important)

The full project is bigger than one short session, so build it in this order. Each phase gives a working result on its own:

1. **Phase 1, the core (do this first):** lab setup, Scenario A attack, fail2ban protection, Scenario B attack, before/after numbers. Even if nothing else is finished, this is already a valid project.
2. **Phase 2, the backend:** the Python API receives events and stores them in the database.
3. **Phase 3, the dashboard and the email alert:** the dashboard displays the stored data, and email is sent on ban.
4. **Phase 4, polish:** README, diagram, screenshots, demo rehearsal.

If time runs short, finish Phase 1 and Phase 4 first, and present whatever part of Phases 2 and 3 works.
