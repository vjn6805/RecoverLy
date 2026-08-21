from typing import List, Optional, Dict, Any
from datetime import datetime

from sqlalchemy.orm import Session
from sqlalchemy import desc, func

from backend.app.models import Event, Case
from backend.app.events.event_types import EventType, EventActor
from backend.app.utils.ids import generate_event_id
from backend.app.utils.logging import get_logger

logger = get_logger(__name__)


class EventStore:
    def __init__(self, db: Session):
        self.db = db

    def append(
        self,
        case_id: str,
        event_type: EventType,
        actor: EventActor,
        payload: Optional[Dict[str, Any]] = None,
        correlation_id: Optional[str] = None,
    ) -> Event:
        event = Event(
            id=generate_event_id(),
            case_id=case_id,
            event_type=event_type,
            actor=actor,
            payload=payload,
            correlation_id=correlation_id,
        )
        self.db.add(event)
        self.db.commit()
        self.db.refresh(event)

        logger.debug(
            "Event appended",
            extra={
                "case_id": case_id,
                "event_type": event_type.value,
                "actor": actor.value,
                "event_id": event.id,
            },
        )
        return event

    def get_events_for_case(
        self,
        case_id: str,
        event_types: Optional[List[EventType]] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[Event]:
        query = self.db.query(Event).filter(Event.case_id == case_id)
        if event_types:
            query = query.filter(Event.event_type.in_(event_types))
        return query.order_by(Event.timestamp).offset(skip).limit(limit).all()

    def get_events_by_correlation_id(self, correlation_id: str) -> List[Event]:
        return (
            self.db.query(Event)
            .filter(Event.correlation_id == correlation_id)
            .order_by(Event.timestamp)
            .all()
        )

    def get_event_count_for_case(self, case_id: str) -> int:
        return self.db.query(Event).filter(Event.case_id == case_id).count()

    def get_latest_event(self, case_id: str) -> Optional[Event]:
        return (
            self.db.query(Event)
            .filter(Event.case_id == case_id)
            .order_by(desc(Event.timestamp))
            .first()
        )

    def get_events_by_actor(
        self,
        actor: EventActor,
        skip: int = 0,
        limit: int = 100,
    ) -> List[Event]:
        return (
            self.db.query(Event)
            .filter(Event.actor == actor)
            .order_by(desc(Event.timestamp))
            .offset(skip)
            .limit(limit)
            .all()
        )

    def get_event_type_counts(self, case_id: str) -> Dict[str, int]:
        results = (
            self.db.query(Event.event_type, func.count(Event.id))
            .filter(Event.case_id == case_id)
            .group_by(Event.event_type)
            .all()
        )
        return {et.value: count for et, count in results}


def create_event_store(db: Session) -> EventStore:
    return EventStore(db)