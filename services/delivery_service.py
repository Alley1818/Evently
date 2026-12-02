from sqlalchemy import select
from sqlalchemy import func
import httpx
import random
from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session

from models import (
    Delivery,
    DeliveryAttempt,
    DeliveryStatus,
    Event,
    Endpoint
)

from services.http_service import send_event


base_seconds = 10
max_seconds = 3600


def process_delivery(
    db: Session,
    delivery: Delivery,
    event: Event,
    endpoint: Endpoint
):
    attempt = DeliveryAttempt(
        delivery_id=delivery.id,
        attempt_number=len(delivery.attempts) + 1
    )
    delay = min(base_seconds * (2 ** delivery.attempt_number), max_seconds)
    jitter = random.uniform(0, delay * 0.1)

    if attempt.attempt_number > delivery.max_attempts:
        response = httpx.Response(
            status_code=403,
            text="Максимальное количество попыток исчерпано. Больше попыток не будет.",
        )
        err = httpx.HTTPStatusError(
            message=f"Max attempts ({delivery.max_attempts}) exceeded",
            response=response,
        )

        attempt.response_status = response.status_code
        attempt.response_body = response.text
        attempt.error_message = str(err)

        delivery.status = DeliveryStatus.failed
    else:
        try:
            response = send_event(event, endpoint)

            attempt.response_status = response.status_code
            attempt.response_body = response.text

            delivery.status = DeliveryStatus.success

        except httpx.HTTPStatusError as err:
            attempt.response_status = err.response.status_code
            attempt.response_body = err.response.text
            attempt.error_message = str(err)
            delivery.status = Delivery.next_attempt_at(func.now() + timedelta(seconds=delay + jitter))
            delivery.status = DeliveryStatus.retry

        except httpx.RequestError as err:
            attempt.error_message = str(err)

            delivery.status = DeliveryStatus.failed

    db.add(attempt)
    db.commit()

    return attempt


def create_deliveries(db: Session, event: Event):
    statement = select(Endpoint)
    endpoints = db.scalars(statement).all()

    deliveries = []

    for endpoint in endpoints:
        delivery = Delivery(
            event_id=event.id,
            endpoint_id=endpoint.id,
            status=DeliveryStatus.pending
        )

        db.add(delivery)
        deliveries.append(delivery)

    return deliveries

def dispatch_event(db: Session, event: Event):
    deliveries = create_deliveries(db, event)
    db.commit()
    for delivery in deliveries:
        endpoint = db.get(Endpoint, delivery.endpoint_id)
        process_delivery(
            db=db,
            delivery=delivery,
            event=event,
            endpoint=endpoint
        )
        