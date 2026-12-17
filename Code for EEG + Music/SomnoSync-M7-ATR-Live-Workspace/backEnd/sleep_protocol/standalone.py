"""Minimal deployment: python -m uvicorn sleep_protocol.standalone:app."""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from .api import router, service, m7_player

@asynccontextmanager
async def lifespan(app):
    yield
    m7_player.close()
    service.stop('application_shutdown')

app = FastAPI(title='EEG Online Five-Stage and Sleep Protocol Research API', version='3.0.0', lifespan=lifespan)
app.include_router(router)
dist = Path(__file__).resolve().parents[2] / 'frontEnd' / 'dist'
if dist.is_dir():
    app.mount('/', StaticFiles(directory=dist, html=True), name='protocol-web')
