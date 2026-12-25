import logging

import httpx
from fastapi import APIRouter, HTTPException

from app.core.config import get_settings
from app.modules.chatbot import repository
from app.modules.chatbot.mapper import provider_response_to_chat
from app.modules.chatbot.schemas import ChatRequest, ChatResponse

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/chatbot", tags=["Chatbot"])


@router.post("", response_model=ChatResponse)
async def chat(data: ChatRequest):
    settings = get_settings()
    if not settings.llm_api_url:
        raise HTTPException(status_code=503, detail="Chatbot is not configured")
    payload = {"message": data.message}
    if settings.llm_model:
        payload["model"] = settings.llm_model
    try:
        body = await repository.request_provider(settings, payload)
    except httpx.HTTPError as exc:
        logger.exception("LLM API request failed")
        raise HTTPException(status_code=502, detail="Chatbot provider is unavailable") from exc
    try:
        answer = body["answer"]
        if not isinstance(answer, str) or not answer.strip():
            raise ValueError("The LLM response has no usable answer")
    except (ValueError, KeyError) as exc:
        logger.exception("LLM API returned an invalid response")
        raise HTTPException(status_code=502, detail="Chatbot provider returned an invalid response") from exc
    return provider_response_to_chat(answer)
