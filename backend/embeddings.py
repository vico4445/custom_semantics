"""
Module de gestion des embeddings.

Charge la matrice (N×300) L2-normalisée et le vocabulaire au démarrage.
Toutes les opérations de similarité sont de simples produits scalaires numpy.
"""

import json
import unicodedata
from pathlib import Path
from typing import Optional

import numpy as np

from backend.config import settings

# Globals chargés une seule fois au démarrage
MATRIX: Optional[np.ndarray] = None   # shape (N, 300), float32, L2-normalisé
VOCAB: Optional[dict] = None          # word -> index
INDEX_TO_WORD: Optional[list] = None  # index -> word


def normalize_word(word: str) -> str:
    """Lowercase, trim, strip accents (NFD → remove combining chars)."""
    word = word.strip().lower()
    word = unicodedata.normalize("NFD", word)
    word = "".join(c for c in word if unicodedata.category(c) != "Mn")
    return word


def load():
    global MATRIX, VOCAB, INDEX_TO_WORD

    emb_path = Path(settings.embeddings_path)
    vocab_path = Path(settings.vocab_path)

    if not emb_path.exists() or not vocab_path.exists():
        raise FileNotFoundError(
            f"Fichiers embeddings introuvables ({emb_path}, {vocab_path}). "
            "Exécutez d'abord : python scripts/prepare_embeddings.py"
        )

    MATRIX = np.load(str(emb_path))
    with open(vocab_path, encoding="utf-8") as f:
        VOCAB = json.load(f)

    INDEX_TO_WORD = {idx: word for word, idx in VOCAB.items()}

    print(f"Embeddings chargés : {len(VOCAB)} mots, matrice {MATRIX.shape}")


def get_embedding(word: str) -> Optional[np.ndarray]:
    idx = VOCAB.get(normalize_word(word))
    if idx is None:
        return None
    return MATRIX[idx]


def compute_top1000(target_word: str) -> dict:
    """
    Calcule la similarité cosinus entre le mot cible et tous les mots du vocab.
    Retourne un dict {word: rank} pour les 1001 mots les plus proches.
    rank 0 = le mot cible lui-même, rank 1 = le plus proche voisin, etc.
    """
    target_vec = get_embedding(target_word)
    if target_vec is None:
        raise ValueError(f"Mot '{target_word}' absent du vocabulaire")

    # Produit matriciel vectorisé : cosine = dot (vecteurs déjà normalisés)
    similarities = MATRIX @ target_vec  # shape (N,)

    # Top 1001 (inclut le mot cible lui-même)
    k = min(1001, len(VOCAB))
    top_indices = np.argpartition(similarities, -k)[-k:]
    top_indices = top_indices[np.argsort(similarities[top_indices])[::-1]]

    lookup = {}
    for rank, idx in enumerate(top_indices):
        word = INDEX_TO_WORD[idx]
        lookup[word] = rank

    return lookup


def score_guess(word: str, target_vec: np.ndarray, top1000_lookup: dict) -> dict:
    """
    Calcule le score d'une devinette.
    Retourne un dict avec : score, rank, tier, display.
    """
    vec = get_embedding(word)
    if vec is None:
        return {"error": "not_in_vocabulary"}

    similarity = float(np.dot(vec, target_vec))
    score_pct = round(similarity * 100, 2)

    if word in top1000_lookup:
        rank = top1000_lookup[word]
        if rank == 0:
            return {
                "score": 100.0,
                "rank": 0,
                "tier": "exact",
                "display": "100",
            }
        return {
            "score": score_pct,
            "rank": rank,
            "tier": _tier_by_rank(rank),
            "display": str(rank),
        }
    else:
        return {
            "score": score_pct,
            "rank": None,
            "tier": _tier_by_score(score_pct),
            "display": f"{score_pct:.2f}%",
        }


def _tier_by_rank(rank: int) -> str:
    if rank <= 10:
        return "scorching"
    if rank <= 50:
        return "hot"
    if rank <= 200:
        return "warm"
    if rank <= 500:
        return "lukewarm"
    return "cold"


def _tier_by_score(score: float) -> str:
    if score >= 50:
        return "lukewarm"
    if score >= 30:
        return "cold"
    return "frigid"
