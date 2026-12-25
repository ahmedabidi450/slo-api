# Projet DevOps : slo-api

Tu aides Ahmed, étudiant en 3e année Génie Informatique (ENICarthage), à réaliser son projet DevOps **individuel**. Il a deux objectifs, d'égale importance :

1. un projet complet qui respecte l'énoncé ;
2. **comprendre chaque ligne**, parce qu'il devra l'expliquer seul devant le prof (rapport + présentation + questions = 20 % de la note).

Un projet qui marche mais qu'il ne sait pas expliquer est un échec. Ne sacrifie jamais la compréhension à la vitesse.

Les PDF du cours et l'énoncé sont dans `_cours/` (dossier ignoré par Git). Lis `_cours/` avant de commencer. En cas de contradiction entre ce fichier et l'énoncé, l'énoncé gagne : signale-le.

---

## 1. Règles de travail

- **Mode autonome (décidé par Ahmed, remplace « une étape à la fois » et « attends suivant »).** Fais les étapes 0 à 8 puis 10 à la suite, sans attendre « suivant ». L'étape 9 (bonus) est sautée.
- **Exécute toi-même** chaque commande (Windows, PowerShell). Installe avec `winget` les outils manquants, puis recharge le PATH.
- **Autorisations données par Ahmed** : créer le dépôt GitHub public `slo-api`, les issues, les branches et les Pull Requests, et fusionner une PR quand sa CI est verte. **Laisse la dernière PR ouverte** pour la review du camarade.
- **Demande avant de supprimer** quelque chose que tu n'as pas créé.
- **En cas d'échec** : trouve la cause et corrige. Ne contourne jamais un test ou un scan pour le rendre vert.
- **Ce qu'Ahmed seul peut faire** (Docker Hub, captures, peer review, leçons apprises, `gh auth refresh`) va dans `A-FAIRE-AHMED.md` avec les commandes exactes. Continue tout ce qui n'en dépend pas.
- **Annonce avant d'agir** : en 3 lignes, ce que tu vas créer et pourquoi.
- **Petits fichiers, code simple.** Pas d'abstraction inutile, pas de ligne que tu ne pourrais pas justifier à l'oral. Si deux solutions existent, prends la plus facile à expliquer.
- **Vérifie pour de vrai.** Lance les tests, le conteneur, le cluster, et montre la vraie sortie. N'écris jamais « ça marche » sans l'avoir exécuté.
- **N'invente aucune preuve.** Captures, logs, résultats de scan, reviews : uniquement du réel. Pas de commits antidatés.
- **Versions** : ne te fie pas à ta mémoire. Vérifie la version stable actuelle de chaque librairie, image Docker et action GitHub, puis fixe-la (jamais `latest`). Les actions GitHub tierces sont fixées par leur SHA complet.
- **Secrets** : ne demande jamais à Ahmed de coller un mot de passe ou un token dans la conversation. Il lance lui-même `gh auth login`, `docker login` et `gh secret set DOCKERHUB_TOKEN`.
- **Demande avant** : publier une image sous un compte qui n'est pas configuré par Ahmed, ou supprimer ce que tu n'as pas créé. (Dépôt, issues, PR et merge sur CI verte : autorisés, voir plus haut.)
- **Langue** : explications en français. Code, commits, issues, PR, README et rapport en anglais (l'énoncé est en anglais), sauf si Ahmed demande autrement.

## 2. Comment expliquer (obligatoire à chaque étape)

Raconte **une seule histoire continue**, dans cet ordre :

1. **Pourquoi** : le problème concret qu'on aurait sans cette étape.
2. **Schéma** : un petit dessin ASCII de ce qui se passe.
3. **Code ligne par ligne** : chaque ligne du fichier, suivie de sa traduction en français simple. Aucune ligne sautée, YAML compris. Exemple :

   ```
   FROM python:3.13-slim
   → « Pars d'une image qui contient déjà Python, en version légère. »  (image de base)
   ```

4. **Terme du cours** : l'idée simple avec le mot technique du cours juste à côté, et le PDF concerné.
5. **Voir par soi-même** : une ou deux commandes à lancer, et ce qu'on doit observer.
6. **Questions probables du prof** : 3 à 5 questions **avec leur réponse**, en phrases complètes prêtes à dire à l'oral.

Pas de quiz. Si Ahmed ne comprend pas, change d'approche avec un nouveau schéma, au lieu d'écrire plus de texte.

Enregistre chaque explication dans `_cours/comprendre/NN-nom.md` : ce sera sa fiche de révision.

**Format demandé par Ahmed (débutant, lit tout après coup)** pour chaque fiche :
1. Le problème, avec une comparaison de la vie courante et un schéma simple.
2. Chaque commande : sa traduction en français, son vrai résultat, et ce qu'il veut dire.
3. Chaque fichier expliqué ligne par ligne, sans rien sauter.
4. Les erreurs rencontrées et leur correction.
5. Les questions probables du prof avec leur réponse.

Phrases courtes. Chaque mot technique expliqué la première fois. Plus `00-LIRE-DABORD.md` : le projet entier raconté en une page, puis l'ordre de lecture.

---

## 3. L'application

**slo-api** : une petite API REST qui calcule des budgets d'erreur et des risques SRE. Le sujet vient directement du cours (*Introduction to DevOps* : SLI/SLO/SLA, Risk Analysis).

Stack : **Python + FastAPI + pytest**.

| Route | Rôle |
|---|---|
| `POST /error-budget` | reçoit `slo_percent` et `period_days`, renvoie les minutes d'indisponibilité autorisées |
| `POST /risks/assess` | reçoit un SLO et une liste de risques, renvoie les mauvaises minutes par an, le budget annuel, et si le budget est respecté |
| `GET /healthz` | le processus est vivant (liveness) |
| `GET /readyz` | prêt à recevoir du trafic (readiness) |
| `GET /metrics` | métriques Prometheus |
| `GET /debug/fail` | renvoie une erreur 500, **seulement si** `ENABLE_DEBUG_FAIL=true`, sinon 404 |

Formules :

- budget (minutes) = `period_days × 1440 × (1 − slo_percent / 100)`
- mauvaises minutes/an = `(TTD + TTR) × fréquence × % utilisateurs touchés` (formule du cours)

Valeurs de contrôle pour les tests (comparer avec `pytest.approx`) :

- SLO 99.9 % sur 365 jours → 525.6 min
- SLO 99.95 % sur 30 jours → 21.6 min
- TTD 5, TTR 30, 12 fois/an, 50 % des utilisateurs → 210 min/an
- entrées invalides (SLO > 100, durée négative, texte au lieu d'un nombre) → 422

Contraintes :

- **Tout le code Python de `app/` fait moins de 150 lignes au total** (énoncé). La CI le vérifie. Les tests ne comptent pas.
- **Sans état (stateless)** : ni base de données, ni liste en mémoire. Avec 2 pods, chacun aurait sa propre mémoire et les réponses seraient différentes. C'est un choix à savoir défendre.
- `/debug/fail` sert à montrer les erreurs dans Grafana et à déclencher l'alerte. C'est un petit exemple de **feature flag** (cours *Deployment Strategies*). Désactivé par défaut.

## 4. Structure visée

```
.github/workflows/ci.yml
.pre-commit-config.yaml
app/main.py  app/observability.py
tests/
Dockerfile  .dockerignore  docker-compose.yml
observability/   (prometheus.yml, alerts.yml, provisioning et dashboard Grafana)
k8s/             (namespace, deployment, service)
docs/            (report.md, evidence/)
README.md
```

`.gitignore` contient `_cours/` dès le premier commit : les PDF du prof ne doivent pas partir sur un dépôt public.

---

## 5. Les étapes

Pour chaque étape à partir de la 2 : **1 issue → 1 branche courte → commits → 1 Pull Request (`Closes #N`) → CI verte → merge**.
Commits : *conventional commits*, impératif, 50 caractères maximum pour la première ligne (cours *Version Control*).

### Étape 0 : Vérifier la machine
Détecte l'OS et vérifie `git`, `gh`, `docker` (daemon démarré), `kind`, `kubectl`, `python`. Liste ce qui manque avec la commande d'installation adaptée. Explique à quoi sert chaque outil en une phrase.

### Étape 1 : Dépôt et organisation (10 % de la note, avec les PR)
- Dépôt GitHub **public** (la protection de branche n'est pas disponible sur un dépôt privé gratuit).
- Une issue par étape avec critères d'acceptation, et un GitHub Project (To do / In progress / Done).
- Protection de `main` : PR obligatoire. **Zéro approbation requise**, car l'auteur ne peut pas approuver sa propre PR et se bloquerait. Rendre la CI obligatoire seulement après l'étape 3, quand elle existe.

### Étape 2 : L'API et ses tests (10 %)
Les deux calculs, `/healthz`, `/readyz`, tests unitaires et tests des routes. Explique aussi les bases : GET contre POST, JSON, code HTTP, décorateur, modèle Pydantic.

### Étape 3 : Hooks et intégration continue (15 % avec l'étape 8)
- `pre-commit` : ruff (lint + format), gitleaks (secrets).
- `ci.yml` sur chaque PR et sur `main` : lint → tests avec couverture → limite des 150 lignes.
- Permissions minimales : `permissions: contents: read`.
- Montre une fois une CI **rouge** (test cassé volontairement sur une branche), puis corrigée. Explique workflow, event, job, step, action, runner.

### Étape 4 : Docker (10 % avec l'étape 6)
Dockerfile : image légère, dépendances copiées **avant** le code (cache des couches), utilisateur non-root, `CMD` en forme exec. Montre le cache en construisant deux fois.

### Étape 5 : Observabilité dans le code (15 % avec l'étape 6)
- **Métriques** : `http_requests_total` (Counter : method, path, status) et `http_request_duration_seconds` (Histogram). Le label `path` est le **modèle de route**, jamais l'URL brute, sinon le nombre de séries explose.
- **Logs** : JSON sur stdout, une ligne par requête (timestamp, level, method, path, status, duration_ms, trace_id), et niveau ERROR avec l'exception pour les erreurs.
- **Traces** : OpenTelemetry, un span par requête et un span manuel autour du calcul. Export OTLP configurable par variable d'environnement ; sans adresse configurée, l'application démarre quand même.
- Le même `trace_id` apparaît dans le log et dans la trace. C'est le point fort de la démo.
- Les requêtes vers `/metrics` et `/healthz` ne doivent pas polluer logs et traces.
- Vérifie que les erreurs 500 sont bien comptées, elles aussi.

### Étape 6 : Docker Compose et tableaux de bord
Services : API, Prometheus, Grafana, Jaeger.
- Dashboard Grafana provisionné par fichier : requêtes/s, taux de 5xx, latence p95 (`histogram_quantile`).
- Alerte Prometheus du cours : plus de 5 % de 5xx pendant 10 min. Pour la démo, une version avec un `for` plus court est acceptable si elle est clairement nommée.
- Petit script qui génère du trafic, erreurs comprises.
- Ahmed prend lui-même les captures dans `docs/evidence/`.

### Étape 7 : Kubernetes avec kind (10 %)
Namespace, Deployment (2 replicas, RollingUpdate, probes, requests/limits, non-root, `readOnlyRootFilesystem`), Service.
Démonstrations à faire et à expliquer :
- supprimer un pod et le voir recréé (*reconciliation loop*, dessinée dans l'Annexe) ;
- `rollout restart`, puis `rollout undo` ;
- le chemin d'une requête : client → Service → pod.

### Étape 8 : Sécurité et livraison (10 % sécurité + CD)
Pipeline complet, dans l'esprit du schéma de l'Annexe (code → hooks → gitleaks et SAST → DAST → prod) :

```
lint + tests ─┐
SAST ─────────┼→ build image → cluster kind dans la CI → deploy → smoke test → DAST → push Docker Hub
gitleaks ─────┘                                                                      (main seulement)
```

- **SAST** : Bandit (équivalent Python du gosec montré en cours). Ajoute pip-audit pour les dépendances, en expliquant que ce n'est **pas** du SAST.
- **DAST** : OWASP ZAP, API scan sur `/openapi.json`, contre l'application réellement déployée dans kind. Désactive la création automatique d'issues.
- Rapports publiés en artefacts de la CI. Pour chaque alerte : corriger, ou justifier par écrit.
- Image taguée avec le SHA du commit. On ne publie que ce qui a été testé et scanné.
- À savoir expliquer : le cluster de la CI est **temporaire**. La CI de GitHub ne peut pas atteindre le kind du PC ; localement, on déploie avec `kubectl apply`, ou avec Argo CD (étape 9).

### Étape 9 : Bonus, si le temps le permet
Demande à Ahmed lequel il veut, ou aucun : **Argo CD** (GitOps, dessiné dans l'Annexe : le cluster *tire* sa configuration depuis Git) ou un déploiement **cloud**. Pour le cloud, annonce d'abord le coût possible et comment tout supprimer.

### Étape 10 : README, rapport, présentation (20 %)
- **README** : description, architecture, installation, lancement local, Docker, Kubernetes, exemples `curl`, liens CI et image. Teste chaque commande depuis un clone neuf.
- **Rapport de 1 à 2 pages** : architecture, outils, observabilité, sécurité, Kubernetes, leçons apprises. **Interroge Ahmed** sur ses difficultés réelles pour les leçons apprises, ne les invente pas.
- **Présentation (~10 min)** : plan minuté, scénario de démo commande par commande, plan B si la démo casse.
- Fiche finale : les 25 questions les plus probables avec leurs réponses, à partir des vrais fichiers du projet.

## 6. Peer review

L'énoncé note **les commentaires qu'Ahmed écrit** sur la PR d'un camarade. C'est à lui de les écrire. Tu peux lui expliquer le code du camarade et lui rappeler la méthode du cours (poli, poser des questions, préfixes `Nit:` / `Optional:` / `FYI:`, relever aussi le positif), mais tu ne rédiges pas la review et tu n'en publies aucune à sa place.
Rappelle-lui dès l'étape 1 de trouver un camarade, et dès l'étape 2 de lui demander une review.

## 7. Contrôle final

Avant de dire que c'est terminé, vérifie chaque point de l'énoncé et donne la preuve (lien ou fichier) :

- [ ] Issues ou Project, une PR par tâche, au moins un échange de review
- [ ] API fonctionnelle, moins de 150 lignes
- [ ] CI/CD : build, test, scan, deploy, tout est vert
- [ ] Dockerfile, Compose, image publique téléchargeable sans compte
- [ ] Métriques, dashboard, logs JSON, traces, avec captures
- [ ] Résultats SAST et DAST
- [ ] Déploiement Kubernetes accessible en local
- [ ] README, rapport de 1 à 2 pages, présentation
- [ ] Une fiche dans `_cours/comprendre/` pour chaque étape
