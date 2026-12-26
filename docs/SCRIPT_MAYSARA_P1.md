# Script personnel — Maysara (P1, Défenseur & envoi d'événements)

*Complément à `docs/SCRIPT_PPT.md` — aligné mot pour mot avec le PPT `SSH-PAM-fail2ban-FR.pptx`.*
**Durée de tes prises de parole : ~3 min 30 sur 9–10 min.** Tu parles aux slides **4, 5, 6, 7 (×2) et 8 (×2)**.
**Légende :** `À LIRE` = texte à dire à voix haute · `À FAIRE` = commandes/actions en direct, **ne pas lire** · `REPÈRE` = moment où tu passes la main.

---

## 0. Avant la présentation — vérifications sur ta VM Ubuntu (P1)

`À FAIRE` (5 minutes avant, dans un terminal root ou avec `sudo`) :

```bash
cd /media/sf_shared/ssh-bruteforce-defense-lab

# 1. Évite l'erreur CRLF du dossier partagé Windows ("set: pipefail: invalid option name")
sed -i 's/\r$//' scripts/*.sh

# 2. Vérifie que le shipper pointe bien vers le backend de Zakaria
cat /opt/bruteforce/backend.env        # API_URL=http://100.111.154.49:8000/events + clé de Zakaria (ne jamais l'afficher au PPT)
sudo systemctl is-active event-shipper fail2ban

# 3. Vérifie la connexion au backend de Zakaria
curl -m 5 -s -o /dev/null -w "docs:%{http_code}\n" http://100.111.154.49:8000/docs   # attendre 200

# 4. Dashboard ouvert dans le navigateur de la VM
#    http://localhost:8080  → champ "API endpoint" = http://100.111.154.49:8000

# 5. Si un ban ou un verrouillage reste d'une répétition :
sudo faillock --user utilisateur_faible --reset
sudo fail2ban-client set sshd unbanip 100.111.216.88
```

`À FAIRE` aussitôt avant chaque scénario (tu lances toujours **la 2ᵉ commande**, Zakaria la 1ʳᵉ, Haytham la 3ᵉ) :

| Scénario | Zakaria (backend) | **Toi (P1, cible)** | Haytham (Kali) |
|---|---|---|---|
| A | `bash scripts/backend_scenario.sh A --reset` | `sudo ATTACKER_IP=100.111.216.88 bash scripts/demo_scenario.sh A` | `bash scripts/attack_scenario.sh A` |
| B1 | `bash scripts/backend_scenario.sh B1 --reset` | `sudo ATTACKER_IP=100.111.216.88 bash scripts/demo_scenario.sh B1` | `bash scripts/attack_scenario.sh B1` |
| B2 | `bash scripts/backend_scenario.sh B2 --reset` | `sudo ATTACKER_IP=100.111.216.88 bash scripts/demo_scenario.sh B2` | `bash scripts/attack_scenario.sh B2` |

Tu confirmation à Haytham en disant simplement : **« C'est prêt, tu peux lancer l'attaque. »**

---

## Slide 4 — Outils (2:00–2:45) · ~15 s

`À LIRE` :

> Pour défendre, nous avons un serveur Ubuntu avec OpenSSH. PAM `faillock` verrouille un compte, fail2ban bannit une adresse IP. Les machines sont reliées par Tailscale, un réseau privé : rien n'est exposé sur Internet.

`REPÈRE` → tu passes la main à **Haytham** (attaque), puis **Zakaria** (surveillance).

---

## Slide 5 — Scénario A : sans protection (2:45–4:30) · ~15 s

`À FAIRE` : `sudo ATTACKER_IP=100.111.216.88 bash scripts/demo_scenario.sh A`
Attends le `READY` (`deny = 0`, `fail2ban : inactive`, `shipper : active`), puis dis « C'est prêt » à Haytham.

`À LIRE` :

> Scénario A : le serveur est sans aucune protection. L'authentification par mot de passe est activée, PAM n'est pas configuré pour verrouiller les comptes, fail2ban est arrêté. Nous lançons le scénario en direct.

`REPÈRE` → **Haytham** lance hydra et montre `soleil1` trouvé en 101,35 s ; **Zakaria** commente les 117 échecs, `Accepted password` et le dashboard en *Alert*.

`À FAIRE` (si le prof veut voir la preuve côté serveur) :
```bash
sudo grep -c "Failed password for" /var/log/auth.log
sudo grep "Accepted password for" /var/log/auth.log | tail -n 2
```

---

## Slide 6 — Solution : deux couches complémentaires (4:30–5:20) · ~45 s — **ton slide phare**

`À LIRE` (lentement, en marquant la pause entre les deux questions) :

> Notre solution repose sur deux couches qui comptent les mêmes échecs, mais posent une question différente.
> PAM faillock demande : **quel compte est visé ?** Il compte les échecs par utilisateur, bloque le compte pour toute IP, et ignore un essai sur un autre nom.
> fail2ban demande : **d'où vient l'attaque ?** Il compte les échecs par adresse IP, bloque l'IP pour tous les comptes, et ignore une attaque répartie sur plusieurs IP.
> Nous renforçons aussi SSH : trois essais par connexion, vingt secondes pour se connecter, et aucun accès direct en root. Tout le déploiement est reproductible avec nos scripts. Nous allons voir chaque couche en direct.

`REPÈRE` → tu passes à B1.

---

## Slide 7 — 5.1 PAM seul (5:20–6:50) · ~25 s + ~20 s à la fin

`À FAIRE` : `sudo ATTACKER_IP=100.111.216.88 bash scripts/demo_scenario.sh B1`
Attends `deny = 3`, `fail2ban : inactive`, `READY` → « C'est prêt » à Haytham.

`À LIRE` :

> Pour PAM, nous configurons `/etc/security/faillock.conf` : `deny = 3`, `unlock_time = 120`, `fail_interval = 900`. Après trois échecs, le compte est verrouillé pendant cent vingt secondes pour toutes les IP, puis il se rouvre. Dans `common-auth` et `common-account`, nous ajoutons les règles `pam_faillock`. Nous lançons le scénario B1 en direct.

`À FAIRE` pendant qu'Haytham teste `nc -vz 100.66.147.38 22` depuis Kali :
```bash
faillock --user utilisateur_faible        # montre le verrouillage
sudo fail2ban-client status sshd          # Currently banned: 0
```
`REPÈRE` → **Haytham** montre que le port 22 répond toujours ; **Zakaria** montre `Account lockout` sans événement `ban`.

`À LIRE` (après Zakaria) :

> Conclusion du 5.1 : PAM protège le compte, mais ce qui reste ouvert, c'est que l'attaquant peut encore se connecter et essayer d'autres comptes ; il peut aussi bloquer exprès le vrai utilisateur. Il nous faut une deuxième couche au niveau réseau.

---

## Slide 8 — 5.2 PAM + fail2ban (6:50–9:20) · ~25 s + ~20 s

`À FAIRE` : `sudo ATTACKER_IP=100.111.216.88 bash scripts/demo_scenario.sh B2`
Attends `deny = 3`, `fail2ban : active`, `Currently banned: 0`, `READY` → « C'est prêt » à Haytham.

`À LIRE` :

> Pour la deuxième couche, fail2ban ajoute une règle : trois échecs en soixante secondes, et l'IP est bannie pendant six cents secondes. L'action personnalisée `notify_backend` appelle `send_event.py` pour envoyer l'événement `ban` au backend. SSH est aussi renforcé : trois essais par connexion, vingt secondes pour se connecter, et pas d'accès root. Nous lançons le scénario B2 en direct.

`À FAIRE` dès qu'Haytham annonce le timeout de `nc -vz` :
```bash
sudo fail2ban-client status sshd          # Banned IP list: 100.111.216.88
sudo nft list ruleset | grep -A3 f2b-chain   # tcp dport 22 ... reject with icmp port-unreachable
cat /var/log/fail2ban.log | grep "Ban " | tail -n 3
```
`REPÈRE` → **Haytham** explique le timeout ; tu enchaînes avec les logs réels du 16 décembre.

`À LIRE` :

> Sur nos logs réels du 16 décembre : la même attaque sur le serveur protégé est bannie une première fois à 14:50:02, après sept échecs, avec le compte verrouillé. L'IP revient ensuite et elle est bannie une deuxième fois à 15:01:42, après trois nouveaux échecs. Entre les deux, onze minutes trente sans aucune tentative dans le journal.

`REPÈRE` → **Zakaria** conclut (email, dashboard vert, bilan 117 vs 10 échecs, 0 vs 2 bans, merci).

---

## Fiche mémoire (à garder sous les yeux)

| Élément | Valeur |
|---|---|
| IP cible (toi, P1) | `100.66.147.38` |
| IP attaquante (Haytham, P2) | `100.111.216.88` |
| Backend (Zakaria, P3) | `100.111.154.49:8000` |
| Compte / mot de passe de test | `utilisateur_faible` / `soleil1` |
| `faillock.conf` | `deny = 3`, `unlock_time = 120`, `fail_interval = 900` |
| `jail.local` `[sshd]` | `maxretry = 3`, `findtime = 60`, `bantime = 600`, `action = %(action_)s + notify_backend` |
| Renforcement SSH | `MaxAuthTries 3`, `LoginGraceTime 20`, `PermitRootLogin no`, `PasswordAuthentication yes` |
| Jail fail2ban | `sshd` (**pas** `ssh`) |
| A → B2 | 101 mots / 101,35 s / `soleil1` trouvé / 0 ban → 10 échecs / mot non trouvé / IP bannie 2 fois |
| Dashboard | `http://localhost:8080`, API endpoint `http://100.111.154.49:8000` |

---

## Si quelque chose ne va pas pendant le live

| Symptôme | Correctif rapide (sur ta VM) |
|---|---|
| `set: pipefail: invalid option name` | `sed -i 's/\r$//' scripts/*.sh` puis relance la commande |
| `401 bad api key` ou events absents | `cat /opt/bruteforce/backend.env` et vérifier avec Zakaria, puis `sudo systemctl restart event-shipper fail2ban` |
| `docs:000` vers `100.111.154.49:8000` | Vérifier `tailscale ping 100.111.154.49` ; si le backend de Zakaria est indisponible, repli local : `bash scripts/backend_scenario.sh B2 --reset` sur ta VM et `API_URL=http://127.0.0.1:8000/events` |
| Ancien ban encore actif | `sudo fail2ban-client set sshd unbanip 100.111.216.88` |
| Compte encore verrouillé | `sudo faillock --user utilisateur_faible --reset` |
| B1 montre quand même un ban | `sudo systemctl stop fail2ban` puis relance `demo_scenario.sh B1` |
| A échoue à trouver le mot de passe | `faillock --user utilisateur_faible --reset`, `deny = 0`, fail2ban arrêté (`demo_scenario.sh A`) |

---

## English quick reference (if the teacher asks in English / EN deck)

- **Slide 4:** "Our defence is an Ubuntu server with OpenSSH. PAM `faillock` locks a user account; fail2ban bans an IP address. All machines are connected through Tailscale, a private network — nothing is exposed to the Internet."
- **Slide 5:** "Scenario A: no protection at all. Password authentication is enabled, no account lockout, fail2ban stopped. We run it live."
- **Slide 6:** "Two layers count the same failures but ask different questions. PAM faillock asks *which account is targeted?* — it counts per user and locks the account from every IP. fail2ban asks *where is the attack coming from?* — it counts per IP and blocks that IP for every account. We also harden SSH: 3 tries per connection, 20 s login grace, no direct root login."
- **Slide 7 (start):** "For PAM we set `/etc/security/faillock.conf`: `deny = 3`, `unlock_time = 120`, `fail_interval = 900`. After three failures the account is locked for 120 seconds from every IP, then reopens."
- **Slide 7 (end):** "PAM protects the account, but the attacker can still connect, try other usernames, or deliberately lock out the real user. We need a second layer at the network level."
- **Slide 8 (start):** "fail2ban adds one rule: 3 failures in 60 seconds, and the IP is banned for 600 seconds. The custom `notify_backend` action calls `send_event.py` to send a `ban` event to the backend."
- **Slide 8 (logs):** "In our real logs from December 16: the first ban happened at 14:50:02 after 7 failures with the account locked; the IP came back and was banned again at 15:01:42 after 3 more failures — 11 min 30 with no attempts in between."
