from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.app.api.database import get_db
from backend.app.api.dependencies import get_orchestrator
from backend.app.conversations.service import (
    add_message,
    create_conversation,
    find_conversation,
    list_recent_messages,
)
from backend.app.orchestration.pipeline import Orchestrator
from backend.app.schemas.contracts import AskRequest, AskResponse

router = APIRouter(prefix="/v1", tags=["chat"])


@router.post("/ask", response_model=AskResponse)
def ask(
    request: AskRequest,
    orchestrator: Orchestrator = Depends(get_orchestrator),
    session: Session = Depends(get_db),
) -> AskResponse:
    if request.conversation_id is None:
        conversation = create_conversation(session)
    else:
        conversation = find_conversation(session, request.conversation_id)
        if conversation is None:
            raise HTTPException(status_code=404, detail="Conversation introuvable")

    previous_messages = list_recent_messages(session, conversation.id)
    history = [
        {"role": message.role, "content": message.content}
        for message in previous_messages
    ]
    history.append({"role": "user", "content": request.question})
    add_message(session, conversation, role="user", content=request.question)

    response = orchestrator.run(request, messages=history)
    add_message(session, conversation, role="assistant", content=response.answer)
    response = response.model_copy(update={"conversation_id": conversation.id})
    session.commit()
    return response
