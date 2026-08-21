from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from sqlalchemy.pool import StaticPool

from backend.app.config import settings


class Base(DeclarativeBase):
    pass


engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False} if settings.database_url.startswith("sqlite") else {},
    poolclass=StaticPool if settings.database_url.startswith("sqlite") else None,
    echo=settings.debug,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    from backend.app.models import case, agent_analysis, diagnosis, policy_decision, quorum, saga, event, outcome, metric
    Base.metadata.create_all(bind=engine)


def reset_db() -> None:
    from backend.app.models import case, agent_analysis, diagnosis, policy_decision, quorum, saga, event, outcome, metric
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)