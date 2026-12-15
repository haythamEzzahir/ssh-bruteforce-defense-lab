"""scripts/analyse.sh run on hand-written auth.log excerpts (real sshd line formats)."""
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "analyse.sh"

# Ubuntu 24.04 rsyslog format (RFC 3339 timestamps).
H = "target-server sshd[2101]:"
SCENARIO_A = f"""\
2026-12-15T10:30:00.101010+01:00 {H} Failed password for utilisateur_faible from 100.64.0.12 port 50001 ssh2
2026-12-15T10:30:01.202020+01:00 {H} message repeated 2 times: [ Failed password for utilisateur_faible from 100.64.0.12 port 50001 ssh2]
2026-12-15T10:30:02.000000+01:00 {H} Failed password for invalid user admin from 100.64.0.12 port 50002 ssh2
2026-12-15T10:30:03.000000+01:00 {H} Failed password for svc-backup.1 from 100.64.0.99 port 50003 ssh2
2026-12-15T10:31:15.000000+01:00 {H} Failed password for utilisateur_faible from 100.64.0.12 port 50004 ssh2
2026-12-15T10:31:16.000000+01:00 {H} Accepted password for utilisateur_faible from 100.64.0.12 port 50005 ssh2
2026-12-15T10:31:16.100000+01:00 {H} pam_unix(sshd:session): session opened for user utilisateur_faible(uid=1001)
"""

# Ubuntu 22.04 / journalctl format, with a PAM lockout.
SCENARIO_B = """\
Dec 15 11:00:00 target-server sshd[3001]: Failed password for utilisateur_faible from 100.64.0.12 port 51001 ssh2
Dec 15 11:00:02 target-server sshd[3001]: Failed password for utilisateur_faible from 100.64.0.12 port 51001 ssh2
Dec 15 11:00:04 target-server sshd[3001]: Failed password for utilisateur_faible from 100.64.0.12 port 51001 ssh2
Dec 15 11:00:05 target-server sshd[3001]: pam_faillock(sshd:auth): Consecutive login failures for user utilisateur_faible account temporarily locked
"""


def analyse(tmp_path, text):
    log = tmp_path / "auth.log"
    log.write_text(text)
    res = subprocess.run(["bash", str(SCRIPT), str(log)], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    return res.stdout


def section(report, title):
    """Non-empty lines under '== title ==' up to the next '==' header."""
    lines = report.splitlines()
    start = lines.index(f"== {title} ==") + 1
    out = []
    for line in lines[start:]:
        if line.startswith("=="):
            break
        if line.strip():
            out.append(" ".join(line.split()))
    return out


def test_total_counts_repeated_messages(tmp_path):
    # 1 + 2 (repeated) + 1 + 1 + 1
    assert section(analyse(tmp_path, SCENARIO_A), "Total failed attempts") == ["6"]


def test_top_ips_are_weighted_and_sorted(tmp_path):
    assert section(analyse(tmp_path, SCENARIO_A), "Top attacking IPs") == [
        "5 100.64.0.12",
        "1 100.64.0.99",
    ]


def test_usernames_include_invalid_users_and_punctuation(tmp_path):
    assert section(analyse(tmp_path, SCENARIO_A), "Targeted usernames") == [
        "4 utilisateur_faible",
        "1 admin",  # ties: alphabetical
        "1 svc-backup.1",
    ]


def test_successful_login_shows_who_and_from_where(tmp_path):
    assert section(analyse(tmp_path, SCENARIO_A), "Successful logins (password found?)") == [
        "1 utilisateur_faible from 100.64.0.12",
    ]


def test_no_successful_login_says_none(tmp_path):
    assert section(analyse(tmp_path, SCENARIO_B), "Successful logins (password found?)") == [
        "none",
    ]


def test_duration_from_rfc3339_timestamps(tmp_path):
    lines = section(analyse(tmp_path, SCENARIO_A), "First and last failed attempt")
    assert lines[-1] == "Duration: 75 s"  # 10:30:00.1 -> 10:31:15.0


def test_duration_from_classic_syslog_timestamps(tmp_path):
    lines = section(analyse(tmp_path, SCENARIO_B), "First and last failed attempt")
    assert lines[-1] == "Duration: 4 s"


def test_pam_lockout_is_reported(tmp_path):
    lines = section(analyse(tmp_path, SCENARIO_B), "Account lockouts (pam_faillock)")
    assert len(lines) == 1 and "utilisateur_faible" in lines[0]


def test_clean_log_reports_zero_once(tmp_path):
    report = analyse(tmp_path, "Dec 15 11:00:00 target-server sshd[1]: Server listening on 0.0.0.0 port 22.\n")
    assert section(report, "Total failed attempts") == ["0"]
    assert section(report, "Top attacking IPs") == ["none"]
    assert section(report, "Account lockouts (pam_faillock)") == ["none found"]


def test_missing_log_file_fails_with_usage(tmp_path):
    res = subprocess.run(["bash", str(SCRIPT), str(tmp_path / "nope.log")],
                         capture_output=True, text=True)
    assert res.returncode == 1
    assert "Usage" in res.stdout + res.stderr
