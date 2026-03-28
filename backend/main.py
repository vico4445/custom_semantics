from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from backend import embeddings
from backend.routers import admin, game


@asynccontextmanager
async def lifespan(app: FastAPI):
    embeddings.load()
    yield


app = FastAPI(title="Sémantique", lifespan=lifespan)

app.include_router(game.router, prefix="/api")
app.include_router(admin.router, prefix="/api")

# Servir le frontend en dernier (catch-all)
app.mount("/", StaticFiles(directory="frontend", html=True), name="frontend")
