import httpx

from app.core.config import Settings


async def request_provider(settings: Settings, payload: dict[str, str]) -> dict:
    headers = (
        {"Authorization": f"Bearer {settings.llm_api_key}"}
        if settings.llm_api_key
        else {}
    )
    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.post(
            settings.llm_api_url,
            json=payload,
            headers=headers,
        )
        response.raise_for_status()
    return response.json()
