# Plan : Clone de Cémantix — Jeu de devinette sémantique français

## Context
Construire un clone de cemantix.certitudes.org où l'admin choisit un mot cible, et les utilisateurs soumettent des mots pour recevoir un score de similarité sémantique (chaud/froid). Le projet est vide, tout est à créer.

**Choix validés :**
- Modèle : FastText `cc.fr.300` (Facebook, Common Crawl + Wikipedia FR)
- Sessions : client-side uniquement (localStorage), pas de BDD
- Backend : Python + FastAPI

---

## Architecture

```
custom_semantics/
├── requirements.txt
├── .env.example
├── .gitignore
├── PLAN.md
├── scripts/
│   └── prepare_embeddings.py    # One-time : download + precompute .npy
├── data/
│   ├── .gitignore               # Ignore les fichiers volumineux
│   ├── embeddings.npy           # Matrice (N×300) L2-normalisée, float32
│   └── vocab.json               # {word: index}
├── backend/
│   ├── __init__.py
│   ├── main.py                  # FastAPI app + lifespan startup
│   ├── config.py                # Settings via pydantic-settings + .env
│   ├── embeddings.py            # Chargement matrice, cosine similarity, top1000
│   ├── game_state.py            # Singleton: mot cible + top1000 lookup
│   └── routers/
│       ├── __init__.py
│       ├── game.py              # POST /api/guess, GET /api/stats
│       └── admin.py             # POST /api/admin/login, POST /api/admin/set-word
└── frontend/
    ├── index.html               # Interface joueur
    ├── admin.html               # Interface admin
    ├── style.css                # Gradient couleurs chaud/froid
    └── app.js                   # Logique jeu, fetch, localStorage, rendu historique
```

---

## Étapes d'implémentation

### 1. Fichiers de configuration projet
- `requirements.txt` : `fastapi`, `uvicorn[standard]`, `numpy`, `python-dotenv`, `python-jose[cryptography]`, `bcrypt`, `python-multipart`, `pydantic-settings`
- `.env.example` : `ADMIN_PASSWORD=changeme`, `SECRET_KEY=change-this`
- `.gitignore` : ignorer `data/*.npy`, `data/*.vec`, `data/*.bin`, `data/vocab.json`, `.env`

### 2. `scripts/prepare_embeddings.py`
- Télécharger `cc.fr.300.vec.gz` depuis `dl.fbaipublicfiles.com`
- Charger avec `gensim.models.KeyedVectors.load_word2vec_format(..., binary=False)`
- Filtrer aux 500 000 premiers mots (triés par fréquence dans le fichier)
- L2-normaliser toute la matrice : `matrix / np.linalg.norm(matrix, axis=1, keepdims=True)`
- Sauvegarder `embeddings.npy` (float32, ~600 MB) + `vocab.json`

### 3. `backend/embeddings.py`
- Globals : `MATRIX: np.ndarray`, `VOCAB: dict[str, int]`, `INDEX_TO_WORD: list[str]`
- `load()` : charge `.npy` et `vocab.json` au démarrage
- `get_embedding(word)` → `np.ndarray | None`
- `compute_top1000(target_word)` :
  - `similarities = MATRIX @ target_vec` (vectorisé, ~1ms pour 500k mots)
  - `np.argpartition` pour extraire top 1001
  - Retourne `{word: rank}` dict (rank 0 = mot exact, 1-1000 = voisins proches)
- `score_guess(word, target_vec, top1000_lookup)` → dict avec `score`, `rank`, `tier`, `display`

### 4. `backend/game_state.py`
- Classe `GameState` avec `target_word`, `target_vec`, `top1000_lookup`
- Méthode `set_target(word)` : appelle `compute_top1000`, met à jour l'état
- Singleton module-level `game_state = GameState()`

### 5. `backend/config.py` + `backend/main.py`
- Config via `pydantic-settings` + `.env`
- `lifespan` : appelle `embeddings.load()` au démarrage
- Mount `StaticFiles(directory="frontend", html=True)`

### 6. `backend/routers/game.py`
```
POST /api/guess
  Body: {"word": "chien"}
  → {"word": "chien", "score": 72.34, "rank": 450, "display": "450", "tier": "lukewarm"}
  → {"error": "not_in_vocabulary"} ou {"error": "no_target_word"}

GET /api/stats
  → {"has_target": true, "vocabulary_size": 500000}
```
- Normaliser l'entrée : `.lower().strip()`, refuser les espaces
- Ne jamais exposer le mot cible dans les réponses publiques

### 7. `backend/routers/admin.py`
```
POST /api/admin/login    Body: {"password": "..."}  → {"token": "<jwt>"}
POST /api/admin/set-word Bearer JWT, Body: {"word": "liberté"} → {"success": true}
GET  /api/admin/current-word  Bearer JWT → {"word": "liberté"}
```
- JWT avec expiry 4h via `python-jose`
- `bcrypt.checkpw` pour vérifier le mot de passe

### 8. Algorithme de score (tiers)
| Tier | Rank | Couleur |
|------|------|---------|
| `exact` | 0 | rouge vif |
| `scorching` | 1–10 | rouge-orange |
| `hot` | 11–50 | orange |
| `warm` | 51–200 | jaune-orange |
| `lukewarm` | 201–500 | jaune-vert |
| `cold` | 501–1000 | bleu-vert |
| `frigid` | hors top 1000 | bleu clair |

Score affiché : rang (1-1000) si dans le top 1000, sinon similarité brute `XX.XX%`.

### 9. Frontend

**`index.html`** : formulaire de saisie + tableau d'historique trié (meilleur rang en premier)

**`style.css`** : gradient CSS via `--bar-pct` custom property sur `<tr>`, une classe par tier

**`app.js`** :
- Soumission → `POST /api/guess` → update localStorage + re-render tableau
- Historique trié : top 1000 d'abord par rang ASC, puis hors-top par score DESC
- Barre de progression : `barFill = rank ? max(10, 100 - (rank/1000)*90) : score`
- Persistance : sauvegarder/restaurer `guesses` dans `localStorage` au chargement

**`admin.html`** : login → JWT en `sessionStorage` → formulaire set-word

---

## Lancement

```bash
# 1. Install deps
pip install -r requirements.txt
pip install gensim  # uniquement pour le script de préparation

# 2. Préparer les embeddings (une seule fois, ~10-15 min, ~5 GB RAM)
python scripts/prepare_embeddings.py

# 3. Configurer
cp .env.example .env
# Éditer .env : ADMIN_PASSWORD + SECRET_KEY

# 4. Lancer
uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

---

## Vérification

1. Lancer le serveur → vérifier `"Loaded 500000 word embeddings"` dans les logs
2. `GET /api/stats` → `{"has_target": false, "vocabulary_size": 500000}`
3. Se connecter sur `/admin.html` → définir le mot `"maison"`
4. `POST /api/guess {"word": "appartement"}` → score élevé, tier `hot` ou `warm`
5. `POST /api/guess {"word": "maison"}` → `rank: 0, tier: "exact"`
6. `POST /api/guess {"word": "zzzzz"}` → `{"error": "not_in_vocabulary"}`
7. Vérifier persistance : rafraîchir la page → historique restauré depuis localStorage
8. Vérifier que `/api/stats` et `/api/guess` n'exposent jamais le mot cible
