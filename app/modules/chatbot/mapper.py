from app.modules.chatbot.schemas import ChatResponse


def provider_response_to_chat(answer: str) -> ChatResponse:
    return ChatResponse(answer=answer)
