import logging
from sqlalchemy.orm import Session
import time
from db import SessionLocal
from repository import Repository
from services.delivery_service import process_delivery

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)

def send_pending_deliveries(db: Session):
    delivery = Repository.get_pending_delivery(db=db)

    if delivery is None:
        return

    logger.info(
        "Processing delivery_id=%s",
        delivery.id
    )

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


def run_worker():
    logger.info("Worker is working")

    while True:
        try:
            with SessionLocal() as db:
                result = send_pending_deliveries(db=db)

            if result is None:
                time.sleep(1)

        except Exception:
            logger.exception("Worker iteration failed")
            time.sleep(5)


if __name__ == "__main__":
    run_worker()