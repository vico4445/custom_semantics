"""
État du jeu en mémoire (singleton).

Contient le mot cible courant et le lookup top-1000 pré-calculé.
"""

from dataclasses import dataclass, field
from typing import Optional

import numpy as np


@dataclass
class GameState:
    target_word: Optional[str] = None
    target_vec: Optional[np.ndarray] = None
    top1000_lookup: dict = field(default_factory=dict)  # {word: rank}

    def set_target(self, word: str):
        from backend import embeddings

        vec = embeddings.get_embedding(word)
        if vec is None:
            raise ValueError(f"Mot '{word}' absent du vocabulaire")

        self.target_vec = vec
        self.target_word = word
        self.top1000_lookup = embeddings.compute_top1000(word)

    @property
    def has_target(self) -> bool:
        return self.target_word is not None


# Singleton partagé entre tous les modules
game_state = GameState()
