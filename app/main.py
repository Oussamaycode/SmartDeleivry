import logging

from fastapi import FastAPI

from app.core.config import get_settings
from app.modules import auth, chatbot, parcels, people, zones

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

app = FastAPI(title=get_settings().app_name, version="0.1.0")
app.include_router(auth.router)
app.include_router(zones.router)
app.include_router(people.router)
app.include_router(parcels.router)
app.include_router(chatbot.router)


@app.get("/health", tags=["Health"])
def health():
    return {"status": "ok"}
