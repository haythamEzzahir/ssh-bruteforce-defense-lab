# Script PPT — Détection et blocage d'une attaque brute-force SSH

**Format :** présentation **en direct avec live demo** (PowerPoint `docs/SSH-PAM-fail2ban-FR.pptx` + démonstration sur les machines réelles du laboratoire) : le script suit les 8 slides du PPT, mais chaque scénario est montré **en direct**, pas seulement en captures.  
**Hypothèse :** tous les essais ont réussi.  
**Durée :** ~9–10 minutes — **3 voix** : Maysara (défenseur), Haytham (attaquant + dashboard), Zakaria (backend + alertes + docs).  
**Légende :** les lignes en italique entre crochets indiquent le visuel de la slide et les commandes/actions live, **à ne pas lire à voix haute**.

---

## Slide 1 — Titre : Serveur SSH attaqué — 0:00–0:40 — Zakaria

*[Visuel PPT : « Administration système Linux, projet 8 », titre « Détecter et bloquer la force brute avec PAM et fail2ban », 6 chiffres clés (101 mots de passe, 101 s, 0 protection, 3 échecs → compte verrouillé, 600 s de blocage IP, 10 échecs après protection), mention « Attaques menées uniquement sur nos propres machines »]*

**Zakaria :** Bonjour Madame, Monsieur. Nous présentons notre projet d'administration système : détecter et bloquer automatiquement une attaque par force brute sur SSH avec PAM et fail2ban. Je suis Zakaria, accompagné de Maysara et Haytham. Toute la démonstration sera faite en direct sur nos propres machines de laboratoire.

---

## Slide 2 — 1/ Idée — 0:40–1:20 — Zakaria

*[Visuel PPT : « Attaquer notre propre serveur SSH, puis lui apprendre à se défendre » — Attaquer / Détecter / Bloquer]*

**Zakaria :** L'idée est simple : attaquer notre propre serveur SSH, puis lui apprendre à se défendre. **Attaquer** : un outil devine le mot de passe d'un compte de test, mot après mot. **Détecter** : le serveur lit ses échecs de connexion et reconnaît l'attaque. **Bloquer** : il verrouille le compte et bannit l'attaquant, sans aucune intervention. L'objectif est de comparer, chiffres à l'appui, un serveur non protégé et un serveur protégé. Répartition : Maysara s'occupe du serveur et de sa protection, Haytham de l'attaque et du dashboard, et moi du backend, des alertes et de la documentation.

---

## Slide 3 — 2/ Problématique — 1:20–2:00 — Zakaria

*[Visuel PPT : « Comment un serveur SSH peut-il reconnaître une attaque par force brute et l'arrêter tout seul ? » — SSH exposé au réseau / attaque automatique / mot de passe faible]*

**Zakaria :** SSH est exposé au réseau : qui atteint le port 22 peut tenter de se connecter. L'attaque est automatique : hydra teste plusieurs mots de passe à la fois. Et un mot de passe faible suffit, car un mot courant figure dans toutes les listes. Or, par défaut, le serveur écrit les échecs dans son journal mais ne bloque pas l'attaquant et n'alerte personne. Notre problématique est donc : comment un serveur SSH peut-il reconnaître une attaque par force brute et l'arrêter tout seul ? Nous testons trois configurations : sans protection, PAM seul, puis PAM + fail2ban.

---

## Slide 4 — 3/ Outils — 2:00–2:45 — Maysara, puis Haytham, puis Zakaria

*[Visuel PPT : Attaquer (Kali Linux, hydra, wordlist.txt) / Défendre (Ubuntu + OpenSSH, PAM faillock, fail2ban) / Surveiller (event_shipper.py, FastAPI + SQLite, tableau de bord) + notes Tailscale et analyse.sh]*

**Maysara :** Pour défendre, nous avons un serveur Ubuntu avec OpenSSH. PAM `faillock` verrouille un compte, fail2ban bannit une adresse IP. Les machines sont reliées par Tailscale, un réseau privé : rien n'est exposé sur Internet.

**Haytham :** Pour attaquer, j'utilise Kali Linux et hydra, avec une wordlist de cent un mots de passe.

**Zakaria :** Pour surveiller, `event_shipper.py` envoie les événements du journal au backend FastAPI + SQLite, qui stocke, analyse et alerte par email ; le tableau de bord affiche les attaques en direct. Le script `analyse.sh` résume ensuite les logs dans un rapport.

---

## Slide 5 — 4/ Simulation du problème : Scénario A — 2:45–4:30 — Maysara, puis Haytham, puis Zakaria

*[Visuel PPT : Scénario A, serveur sans protection, commande `hydra -l utilisateur_faible -P wordlist.txt -t 4 ssh://TARGET_IP`, `soleil1` trouvé, 101 s (101,35 s), « Rien n'a bloqué l'attaquant », graphe des échecs cumulés / secondes]*

*[Live demo : backend `bash scripts/backend_scenario.sh A --reset` ; cible `sudo bash scripts/demo_scenario.sh A` ; Kali `bash scripts/attack_scenario.sh A`]*

**Maysara :** Scénario A : le serveur est sans aucune protection. L'authentification par mot de passe est activée, PAM n'est pas configuré pour verrouiller les comptes, fail2ban est arrêté. Nous lançons le scénario en direct.

**Haytham :** Je lance exactement la commande hydra présentée : `-l utilisateur_faible`, la wordlist de cent un mots de passe, quatre threads, sur le port SSH. Le mot de passe `soleil1` est placé volontairement à la fin de la liste. Résultat en direct : hydra parcourt toute la liste et trouve `soleil1` en 101 secondes environ — 101,35 s précisément. Je vérifie avec sshpass : la connexion SSH est ouverte. Rien n'a bloqué l'attaquant.

**Zakaria :** Dans le journal du serveur, les échecs de connexion s'accumulent — 117 au total — puis une ligne `Accepted password` apparaît. Sur le dashboard, le statut passe en *Alert : failed logins detected*, l'IP de l'attaquant monte en tête du classement, mais aucune IP n'est bannie et aucune alerte n'est envoyée. Le graphe des échecs cumulés monte jusqu'à 101 s. Conclusion : sans protection, le serveur est vulnérable.

---

## Slide 6 — 5/ Solution : deux couches complémentaires — 4:30–5:20 — Maysara

*[Visuel PPT : PAM faillock « Quel compte est visé ? » (compte par utilisateur, bloque le compte pour toute IP, ignore un essai sur un autre nom) vs fail2ban « D'où vient l'attaque ? » (compte par adresse IP, bloque l'IP pour tous les comptes, ignore une attaque depuis plusieurs IP) + SSH renforcé : 3 essais par connexion, 20 s pour se connecter, pas d'accès root]*

**Maysara :** Notre solution repose sur deux couches qui comptent les mêmes échecs, mais posent une question différente. PAM faillock demande : **quel compte est visé ?** Il compte les échecs par utilisateur, bloque le compte pour toute IP, et ignore un essai sur un autre nom. fail2ban demande : **d'où vient l'attaque ?** Il compte les échecs par adresse IP, bloque l'IP pour tous les comptes, et ignore une attaque répartie sur plusieurs IP. Nous renforçons aussi SSH : trois essais par connexion, vingt secondes pour se connecter, et aucun accès direct en root. Tout le déploiement est reproductible avec nos scripts. Nous allons voir chaque couche en direct.

---

## Slide 7 — 5.1 Solution avec PAM — 5:20–6:50 — Maysara, puis Haytham, puis Zakaria, puis Maysara

*[Visuel PPT : 3 mots de passe faux → compte bloqué 120 s pour toutes les IP, puis il se rouvre ; `# /etc/security/faillock.conf : deny = 3, unlock_time = 120, fail_interval = 900` ; log « Consecutive login failures for user utilisateur_faible account temporarily locked » ; « Ce qui reste ouvert »]*

*[Live demo : backend `bash scripts/backend_scenario.sh B1 --reset` ; cible `sudo bash scripts/demo_scenario.sh B1` ; Kali `bash scripts/attack_scenario.sh B1` ; puis `fail2ban-client status sshd` et test port 22 `nc -vz 100.66.147.38 22`]*

**Maysara :** Pour PAM, nous configurons `/etc/security/faillock.conf` : `deny = 3`, `unlock_time = 120`, `fail_interval = 900`. Après trois échecs, le compte est verrouillé pendant cent vingt secondes pour toutes les IP, puis il se rouvre. Dans `common-auth` et `common-account`, nous ajoutons les règles `pam_faillock`. Nous lançons le scénario B1 en direct.

**Haytham :** Je relance la même attaque hydra. Cette fois, après trois échecs, le compte est verrouillé : même le bon mot de passe est refusé, hydra s'arrête et le mot de passe n'est pas trouvé. Je teste ensuite le port 22 depuis Kali avec `nc -vz` : le port répond toujours et ma connexion TCP aboutit. Donc mon IP n'est pas bloquée : seul le compte est verrouillé.

**Zakaria :** Côté backend, les événements `failed_login` et le verrouillage du compte remontent bien. Le dashboard affiche *Alert* et « Account lockout » dans les événements récents, mais aucun événement `ban`, donc aucune IP bannie et aucun email d'alerte.

**Maysara :** Conclusion du 5.1 : PAM protège le compte, mais ce qui reste ouvert, c'est que l'attaquant peut encore se connecter et essayer d'autres comptes ; il peut aussi bloquer exprès le vrai utilisateur. Il nous faut une deuxième couche au niveau réseau.

---

## Slide 8 — 5.2 Solution avec PAM + fail2ban — 6:50–9:20 — Maysara, puis Haytham, puis Maysara, puis Zakaria

*[Visuel PPT : règle fail2ban 3 échecs en 60 s → IP bannie 600 s ; chronologie réelle du 16 décembre 14:50:02 → 15:01:42, 11 min 30 s sans aucune tentative dans le log, 7 échecs / compte verrouillé / IP bannie, puis 3 échecs / IP bannie de nouveau ; tableau résultat Sans protection vs PAM + fail2ban]*

*[Live demo : backend `bash scripts/backend_scenario.sh B2 --reset` ; cible `sudo bash scripts/demo_scenario.sh B2` ; Kali `bash scripts/attack_scenario.sh B2` ; puis `nc -vz 100.66.147.38 22` (timeout), `fail2ban-client status sshd`, règle firewall `f2b-sshd` / `f2b-chain`, email reçu et dashboard « Protected »]*

**Maysara :** Pour la deuxième couche, fail2ban ajoute une règle : trois échecs en soixante secondes, et l'IP est bannie pendant six cents secondes. L'action personnalisée `notify_backend` appelle `send_event.py` pour envoyer l'événement `ban` au backend. SSH est aussi renforcé : trois essais par connexion, vingt secondes pour se connecter, et pas d'accès root. Nous lançons le scénario B2 en direct.

**Haytham :** Je lance la même attaque hydra. Après trois échecs, mon adresse IP est bannie : les tentatives suivantes n'aboutissent plus, l'attaque s'arrête d'elle-même et le mot de passe n'est pas trouvé. Je reteste le port 22 avec `nc -vz` : cette fois le test reste en timeout, le port est filtré — contrairement au scénario PAM seul. Côté serveur, `fail2ban-client status sshd` affiche l'IP `100.111.216.88` dans la liste des IP bannies, et la règle de blocage est bien présente dans le firewall (`f2b-sshd` / `f2b-chain`).

**Maysara :** Sur nos logs réels du 16 décembre : la même attaque sur le serveur protégé est bannie une première fois à 14:50:02, après sept échecs, avec le compte verrouillé. L'IP revient ensuite et elle est bannie une deuxième fois à 15:01:42, après trois nouveaux échecs. Entre les deux, onze minutes trente sans aucune tentative dans le journal.

**Zakaria :** Le backend reçoit l'événement `ban` et déclenche l'alerte email *Brute-force alert : IP banned*. Le dashboard passe en vert : *Protected : active ban in place*, avec l'IP attaquante dans la liste des bannies. Le bilan chiffré : sans protection, 117 échecs, mot de passe `soleil1` trouvé, aucune IP bannie ; avec PAM + fail2ban, 10 échecs, mot de passe non trouvé, IP bannie deux fois. Sources : `auth_scenario_A.log`, `auth_scenario_B.log` et `banned.txt`, confirmées par `analyse.sh`. En conclusion, la protection est automatique et mesurable, mais le bannissement reste temporaire : un mot de passe fort ou des clés SSH restent indispensables. Merci de votre attention.

---

## Captures et vérifications à préparer pour la démo

| Slide | Capture / vérification nécessaire |
|---|---|
| 5 | Démo A : sortie hydra (`soleil1` trouvé, ~101,35 s) + `auth.log` (échecs puis `Accepted password`) + dashboard état Alert + graphe des échecs cumulés |
| 7 | Démo B1 : sortie hydra arrêtée après 3 tentatives + `faillock --user utilisateur_faible` verrouillé + `nc -vz <ip> 22` qui répond encore + dashboard Alert / Account lockout, aucune IP bannie |
| 8 | Démo B2 : sortie hydra en timeout après 3 tentatives + `nc -vz <ip> 22` en timeout + `fail2ban-client status sshd` + règle firewall `f2b-sshd` / `f2b-chain` + événement `ban` backend + email reçu + dashboard état Protected + tableau comparatif 117 vs 10 échecs, 0 vs 2 bannissements |
