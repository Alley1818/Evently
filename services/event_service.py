from sqlalchemy.orm import Session

from models import Event
from repository import Repository
from services.delivery_service import create_deliveries


def publish_event(db: Session, event_type: str, data: dict) -> Event:
    try:
        new_event = Repository.save_event(
            db=db,
            event_type=event_type,
            data=data
        )

        create_deliveries(db=db, event=new_event)

        db.commit()

    except Exception:
        db.rollback()
        raise

    db.refresh(new_event)
    return new_event