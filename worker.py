from sqlalchemy.orm import Session

from db import SessionLocal
from repository import Repository
from services.delivery_service import process_delivery


def send_pending_deliveries(db: Session):
    delivery = Repository.get_pending_delivery(db=db)

    if delivery is None:
        return

    endpoint = Repository.get_endpoint_by_id(
        endpoint_id=delivery.endpoint_id, db=db
    )

    event = Repository.get_event_by_id(
        event_id=delivery.event_id, db=db
    )

    if event is None or endpoint is None:
        raise RuntimeError(f"Missing event or endpoint for delivery {delivery.id}")

    return process_delivery(
        delivery=delivery,
        endpoint=endpoint,
        event=event,
        db=db
    )


if __name__ == "__main__":
    with SessionLocal() as db:
        send_pending_deliveries(db=db)