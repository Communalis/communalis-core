"""Operations de persistance pour les conversations et leurs messages."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.persistence.models import Conversation, Message

CONTEXT_WINDOW_MESSAGES = 10


def create_conversation(session: Session) -> Conversation:
    conversation = Conversation()
    session.add(conversation)
    session.flush()
    return conversation


def find_conversation(session: Session, conversation_id: UUID) -> Conversation | None:
    return session.scalar(
        select(Conversation).where(Conversation.id == conversation_id)
    )


def list_recent_messages(
    session: Session,
    conversation_id: UUID,
    *,
    limit: int = CONTEXT_WINDOW_MESSAGES,
) -> list[Message]:
    """Retourne les messages chronologiques les plus recents dans la fenetre."""
    newest_first = list(
        session.scalars(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.desc(), Message.id.desc())
            .limit(limit)
        )
    )
    return list(reversed(newest_first))


def add_message(
    session: Session,
    conversation: Conversation,
    *,
    role: str,
    content: str,
) -> Message:
    message = Message(role=role, content=content, conversation=conversation)
    conversation.updated_at = datetime.now(UTC)
    session.add(message)
    session.flush()
    return message


def delete_conversation(session: Session, conversation: Conversation) -> None:
    session.delete(conversation)
    session.flush()
