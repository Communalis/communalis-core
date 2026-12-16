from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, func, inspect, select
from sqlalchemy.orm import Session

from backend.app.core.database import Base
from backend.app.persistence.models import Conversation, Message


def test_conversation_messages_persist_and_delete_with_parent() -> None:
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        conversation = Conversation()
        conversation.messages.extend(
            [
                Message(role="user", content="Question synthétique"),
                Message(role="assistant", content="Réponse synthétique"),
            ]
        )
        session.add(conversation)
        session.commit()
        conversation_id = conversation.id

        persisted = session.scalar(
            select(Conversation).where(Conversation.id == conversation_id)
        )
        assert persisted is not None
        assert [message.content for message in persisted.messages] == [
            "Question synthétique",
            "Réponse synthétique",
        ]

        session.delete(persisted)
        session.commit()
        assert session.scalar(select(func.count()).select_from(Message)) == 0

    engine.dispose()


def test_alembic_upgrade_creates_persistence_schema(tmp_path: Path) -> None:
    repository_root = Path(__file__).resolve().parents[2]
    migration_database = tmp_path / "migrations.db"
    config = Config(str(repository_root / "alembic.ini"))
    config.set_main_option(
        "sqlalchemy.url",
        f"sqlite:///{migration_database.as_posix()}",
    )

    command.upgrade(config, "head")

    engine = create_engine(f"sqlite:///{migration_database.as_posix()}")
    table_names = inspect(engine).get_table_names()
    assert {"alembic_version", "conversations", "messages"} <= set(table_names)

    with Session(engine) as session:
        conversation = Conversation()
        conversation.messages.append(Message(role="user", content="Test"))
        session.add(conversation)
        session.commit()
        assert session.scalar(select(func.count()).select_from(Message)) == 1

    engine.dispose()
