from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from backend.app.api.database import get_db
from backend.app.conversations.service import (
    create_conversation,
    delete_conversation,
    find_conversation,
)
from backend.app.persistence.models import Conversation
from backend.app.schemas.contracts import ConversationMessageResponse, ConversationResponse

router = APIRouter(prefix="/v1/conversations", tags=["conversations"])


def _to_response(conversation: Conversation) -> ConversationResponse:
    return ConversationResponse(
        id=conversation.id,
        created_at=conversation.created_at,
        updated_at=conversation.updated_at,
        messages=[
            ConversationMessageResponse(
                id=message.id,
                role=message.role,
                content=message.content,
                created_at=message.created_at,
            )
            for message in conversation.messages
        ],
    )


@router.post("", response_model=ConversationResponse, status_code=status.HTTP_201_CREATED)
def create_new_conversation(session: Session = Depends(get_db)) -> ConversationResponse:
    conversation = create_conversation(session)
    session.commit()
    session.refresh(conversation)
    return _to_response(conversation)


@router.get("/{conversation_id}", response_model=ConversationResponse)
def resume_conversation(
    conversation_id: UUID,
    session: Session = Depends(get_db),
) -> ConversationResponse:
    conversation = find_conversation(session, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation introuvable")
    return _to_response(conversation)


@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_conversation(
    conversation_id: UUID,
    session: Session = Depends(get_db),
) -> Response:
    conversation = find_conversation(session, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation introuvable")
    delete_conversation(session, conversation)
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
