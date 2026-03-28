"""
Script de préparation des embeddings (à exécuter une seule fois).

Télécharge le modèle FastText cc.fr.300.vec depuis fasttext.cc,
filtre aux MAX_VOCAB mots les plus fréquents, L2-normalise la matrice,
et sauvegarde embeddings.npy + vocab.json dans data/.

Usage:
    pip install gensim  # uniquement pour ce script
    python scripts/prepare_embeddings.py

Temps estimé : 10-20 min. RAM requise : ~5 GB.
"""

import json
import sys
import unicodedata
import urllib.request
from pathlib import Path

import numpy as np


def normalize_word(word: str) -> str:
    """Lowercase, trim, strip accents — doit être identique à backend/embeddings.py."""
    word = word.strip().lower()
    word = unicodedata.normalize("NFD", word)
    word = "".join(c for c in word if unicodedata.category(c) != "Mn")
    return word

DATA_DIR = Path(__file__).parent.parent / "data"
VEC_FILE = DATA_DIR / "cc.fr.300.vec"
VEC_GZ_FILE = DATA_DIR / "cc.fr.300.vec.gz"
EMBEDDINGS_FILE = DATA_DIR / "embeddings.npy"
VOCAB_FILE = DATA_DIR / "vocab.json"

VEC_URL = "https://dl.fbaipublicfiles.com/fasttext/vectors-crawl/cc.fr.300.vec.gz"
MAX_VOCAB = 500_000


def download_model():
    if VEC_FILE.exists():
        print(f"Fichier déjà présent : {VEC_FILE}")
        return
    if VEC_GZ_FILE.exists():
        print(f"Archive déjà présente : {VEC_GZ_FILE}, décompression...")
        _gunzip(VEC_GZ_FILE, VEC_FILE)
        return

    print(f"Téléchargement de {VEC_URL}")
    print("Taille estimée : ~800 MB (compressé), ~4.2 GB (décompressé)")

    def _progress(block_num, block_size, total_size):
        downloaded = block_num * block_size
        if total_size > 0:
            pct = min(100, downloaded * 100 // total_size)
            mb = downloaded / 1024 / 1024
            print(f"\r  {pct}% ({mb:.0f} MB)", end="", flush=True)

    urllib.request.urlretrieve(VEC_URL, VEC_GZ_FILE, _progress)
    print()
    print("Décompression...")
    _gunzip(VEC_GZ_FILE, VEC_FILE)
    print(f"Fichier prêt : {VEC_FILE}")


def _gunzip(src: Path, dst: Path):
    import gzip
    import shutil
    with gzip.open(src, "rb") as f_in, open(dst, "wb") as f_out:
        shutil.copyfileobj(f_in, f_out)


def build_embeddings():
    try:
        from gensim.models import KeyedVectors
    except ImportError:
        print("gensim est requis pour ce script : pip install gensim")
        sys.exit(1)

    print(f"Chargement de {VEC_FILE} (peut prendre 5-10 min)...")
    kv = KeyedVectors.load_word2vec_format(
        str(VEC_FILE), binary=False, encoding="utf-8", limit=MAX_VOCAB
    )

    words = kv.index_to_key
    n = len(words)
    print(f"  {n} mots chargés")

    print("Construction de la matrice...")
    matrix = np.array([kv[w] for w in words], dtype=np.float32)  # (N, 300)

    print("L2-normalisation...")
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms = np.maximum(norms, 1e-9)
    matrix = matrix / norms

    print(f"Sauvegarde dans {EMBEDDINGS_FILE} ({matrix.nbytes / 1e6:.0f} MB)...")
    np.save(str(EMBEDDINGS_FILE), matrix)

    # Normaliser les clés : on garde la première occurrence (la plus fréquente)
    # en cas de collision (ex. "ou" et "où" → tous les deux "ou")
    vocab = {}
    collisions = 0
    for i, word in enumerate(words):
        key = normalize_word(word)
        if key not in vocab:
            vocab[key] = i
        else:
            collisions += 1
    if collisions:
        print(f"  {collisions} collisions après normalisation (entrée la plus fréquente conservée)")

    print(f"Sauvegarde du vocabulaire dans {VOCAB_FILE} ({len(vocab)} entrées)...")
    with open(VOCAB_FILE, "w", encoding="utf-8") as f:
        json.dump(vocab, f, ensure_ascii=False)

    print(f"\nTerminé ! {len(vocab)} mots, matrice {matrix.shape}, {matrix.nbytes / 1e6:.0f} MB")


if __name__ == "__main__":
    DATA_DIR.mkdir(exist_ok=True)

    if EMBEDDINGS_FILE.exists() and VOCAB_FILE.exists():
        print("Les fichiers embeddings.npy et vocab.json existent déjà.")
        answer = input("Reconstruire ? [o/N] ").strip().lower()
        if answer != "o":
            print("Annulé.")
            sys.exit(0)

    download_model()
    build_embeddings()
