
from sqlalchemy import select
from sqlalchemy import func
import httpx
import random
from datetime import datetime, timedelta, timezone

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from models import (
    Delivery,
    DeliveryAttempt,
    DeliveryStatus,
    Event,
    Endpoint
)

from services.http_service import send_event
from models import Subscription


base_seconds = 10
max_seconds = 3600


async def process_delivery(db: AsyncSession, delivery: Delivery, event: Event, endpoint: Endpoint, client: httpx.AsyncClient) -> DeliveryAttempt | None:
    stmt = select(func.coalesce(func.max(DeliveryAttempt.attempt_number), 0)).where(
        DeliveryAttempt.delivery_id == delivery.id
    )

    last_attempt = await db.scalar(stmt)
    attempt_number = last_attempt + 1

    if attempt_number > delivery.max_attempts:
        delivery.status = DeliveryStatus.failed
        delivery.next_attempt_at = None
        await db.commit()
        return None

    attempt = DeliveryAttempt(delivery_id=delivery.id, attempt_number=attempt_number)
    is_retryable = None

    try:
        response = await send_event(event, endpoint, client)

        attempt.response_status = response.status_code
        attempt.response_body = response.text

        delivery.status = DeliveryStatus.success
        delivery.next_attempt_at = None

    except httpx.HTTPStatusError as err:
        attempt.response_status = err.response.status_code
        attempt.response_body = err.response.text
        attempt.error_message = str(err)

        status_code = err.response.status_code
        is_retryable = status_code in (408, 429) or 500 <= status_code < 600

    except httpx.RequestError as err:
        attempt.error_message = str(err)
        is_retryable = isinstance(err, (httpx.TimeoutException, httpx.NetworkError))

    if is_retryable is not None:
        if is_retryable and attempt_number < delivery.max_attempts:
            delay = min(base_seconds * (2 ** (attempt_number - 1)), max_seconds)
            jitter = random.uniform(0, delay * 0.1)
            delay = min(delay + jitter, max_seconds)

            delivery.status = DeliveryStatus.retry
            delivery.next_attempt_at = datetime.now(timezone.utc) + timedelta(seconds=delay)
        else:
            delivery.status = DeliveryStatus.failed
            delivery.next_attempt_at = None

    db.add(attempt)
    await db.commit()

    return attempt


def create_deliveries(db: Session, event: Event):
    statement = (
        select(Endpoint)
        .join(Subscription)
        .where(
            Subscription.event_type == event.event_type,
            Endpoint.is_active.is_(True)
        )
    )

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
        