# P2 Attack Notes (fill during demo)

## Environment
- TARGET_IP (P1 Tailscale):
- BACKEND_URL (P3):
- X-API-Key: (DO NOT COMMIT REAL KEY)
- My attacker IP (Tailscale):
- Test user: utilisateur_faible / soleil1
- Wordlist: wordlist.txt (contains soleil1)

## Commands
```bash
# connectivity
ping <TARGET_IP>
ssh utilisateur_faible@<TARGET_IP>

# Scenario A (unprotected)
time hydra -l utilisateur_faible -P wordlist.txt -t 4 ssh://<TARGET_IP>

# Scenario B1 (PAM lockout only) / B2 (PAM+fail2ban)
time hydra -l utilisateur_faible -P wordlist.txt -t 4 ssh://<TARGET_IP>
```

## Results
| | A: unprotected | B1: PAM lockout | B2: PAM + fail2ban |
|---|---|---|---|
| Attempts before stop | | | |
| Time to stop | | | |
| Password found | | | |
| Attacker IP banned | | | |
| Screenshot file | | | |

## Evidence checklist
- [ ] hydra output screenshot (A shows password found)
- [ ] hydra output screenshot (B1 locked / B2 timeout-ban)
- [ ] P1 `faillock --user utilisateur_faible` output (B1)
- [ ] P1 `fail2ban-client status sshd` output (B2)
- [ ] P1 exported `logs/auth_scenario_A.log` and `logs/auth_scenario_B.log`
- [ ] Dashboard screenshot showing attack -> protected
