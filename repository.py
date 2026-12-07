from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session
from models import Endpoint, Event, Delivery, DeliveryStatus
from models import Subscription
from datetime import datetime, timedelta, timezone


class Repository:
    @staticmethod
    def save_endpoint(url:str, name:str, db:Session):
        new_endpoint = Endpoint(
            url=url,
            name=name
        )

        db.add(new_endpoint)
        db.commit()
        db.refresh(new_endpoint)
        return new_endpoint


    @staticmethod
    def save_event(event_type: str, data: dict, db: Session):
        new_event = Event(
            event_type=event_type,
            data=data,
        )

        db.add(new_event)
        db.flush()
        db.refresh(new_event)
        return new_event


    @staticmethod
    def get_events(db: Session):
        all_events = select(Event).order_by(Event.created_at.desc())
        result = db.scalars(all_events).all()
        return result


    @staticmethod
    def get_related_endpoints(db: Session):
        endpoints = select(Endpoint)
        result = db.scalars(endpoints).all()
        return result


    @staticmethod
    def get_endpoint_by_id(db: Session, endpoint_id:int):
        endpoint = select(Endpoint).where(Endpoint.id == endpoint_id)
        result = db.scalars(endpoint).one_or_none()
        return result


    @staticmethod
    def get_event_by_id(db: Session, event_id: int):
        event = select(Event).where(Event.id == event_id)
        result = db.scalars(event).one_or_none()
        return result


    @staticmethod
    def get_deliveries(db: Session):
        deliveries = select(Delivery).order_by(Delivery.created_at.desc())
        result = db.scalars(deliveries).all()
        return result


    @staticmethod
    def get_delivery_by_id(db: Session, delivery_id: int):
        delivery = (select(Delivery)
                    .where(Delivery.id == delivery_id)
        )
        result = db.scalars(delivery).one_or_none()
        return result


    @staticmethod
    def get_pending_delivery(db: Session):
        statement = (
            select(Delivery)
            .where(
                Delivery.status.in_([
                    DeliveryStatus.pending,
                    DeliveryStatus.retry
                ]),
                Delivery.next_attempt_at <= func.now()
            )
            .order_by(Delivery.next_attempt_at.asc(), Delivery.id.asc())
            .limit(1)
        )

        return db.scalars(statement).one_or_none()

    @staticmethod
    def create_subscription(
            endpoint_id: int,
            event_type: str,
            db: Session
    ):
        subscription = Subscription(
            endpoint_id=endpoint_id,
            event_type=event_type
        )

        db.add(subscription)
        db.flush()

        return subscription

    @staticmethod
    def get_subscriptions(endpoint_id: int, db: Session):
        statement = (
            select(Subscription)
            .where(Subscription.endpoint_id == endpoint_id)
            .order_by(Subscription.id)
        )

        return db.scalars(statement).all()

    @staticmethod
    def get_subscription_by_id(subscription_id: int, db: Session):
        statement = select(Subscription).where(
            Subscription.id == subscription_id
        )

        return db.scalars(statement).one_or_none()

    @staticmethod
    def delete_subscription(subscription: Subscription, db: Session):
        db.delete(subscription)


class AsyncRepository:
    @staticmethod
    async def claim_delivery(
        db: AsyncSession,
        worker_id: str
    ):
        stmt = (
            select(Delivery)
            .where(
                Delivery.status.in_([
                    DeliveryStatus.pending,
                    DeliveryStatus.retry
                ]),
                Delivery.next_attempt_at <= func.now()
            )
            .order_by(Delivery.next_attempt_at.asc(), Delivery.id.asc())
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        result = await db.scalars(stmt)
        delivery = result.one_or_none()

        if delivery is None:
            return None

        delivery.status = DeliveryStatus.processing
        delivery.locked_by = worker_id
        delivery.locked_until = (datetime.now(timezone.utc) + timedelta(seconds=30))
        await db.flush()

        return delivery