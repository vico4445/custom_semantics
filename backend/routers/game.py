from fastapi import APIRouter
from pydantic import BaseModel

from backend import embeddings
from backend.embeddings import normalize_word
from backend.game_state import game_state

router = APIRouter()


class GuessRequest(BaseModel):
    word: str


@router.post("/guess")
def guess(req: GuessRequest):
    word = normalize_word(req.word)

    if not word:
        return {"error": "empty_word"}

    if " " in word or "\t" in word:
        return {"error": "single_word_only"}

    if not game_state.has_target:
        return {"error": "no_target_word"}

    result = embeddings.score_guess(word, game_state.target_vec, game_state.top1000_lookup)
    if "error" not in result:
        result["word"] = word
    return result


@router.get("/stats")
def stats():
    return {
        "has_target": game_state.has_target,
        "vocabulary_size": len(embeddings.VOCAB) if embeddings.VOCAB else 0,
    }
