from datetime import datetime, timedelta, timezone

import bcrypt
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from pydantic import BaseModel

from backend.config import settings
from backend.embeddings import normalize_word
from backend.game_state import game_state

router = APIRouter(prefix="/admin")
bearer = HTTPBearer()


class LoginRequest(BaseModel):
    password: str


class SetWordRequest(BaseModel):
    word: str


def _create_token() -> str:
    expire = datetime.now(timezone.utc) + timedelta(hours=settings.jwt_expiry_hours)
    return jwt.encode(
        {"sub": "admin", "exp": expire},
        settings.secret_key,
        algorithm="HS256",
    )


def _verify_token(credentials: HTTPAuthorizationCredentials = Depends(bearer)):
    try:
        payload = jwt.decode(credentials.credentials, settings.secret_key, algorithms=["HS256"])
        if payload.get("sub") != "admin":
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="unauthorized")
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid_token")


@router.post("/login")
def login(req: LoginRequest):
    password_ok = req.password == settings.admin_password or _check_bcrypt(req.password)
    if not password_ok:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid_password")
    return {"token": _create_token()}


def _check_bcrypt(plain: str) -> bool:
    try:
        stored = settings.admin_password.encode()
        return bcrypt.checkpw(plain.encode(), stored)
    except Exception:
        return False


@router.post("/set-word")
def set_word(req: SetWordRequest, _=Depends(_verify_token)):
    word = normalize_word(req.word)
    if not word:
        raise HTTPException(status_code=400, detail="empty_word")

    try:
        game_state.set_target(word)
    except ValueError:
        raise HTTPException(status_code=404, detail="word_not_in_vocabulary")

    return {"success": True, "word": word}


@router.get("/current-word")
def current_word(_=Depends(_verify_token)):
    if not game_state.has_target:
        return {"word": None}
    return {"word": game_state.target_word}
