from typing import List

from fastapi import FastAPI, Depends, HTTPException, Response
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from db import get_db
from repository import Repository
from schemas import (
    EventCreate, EventResponse, EndpointResponse,
    DeliveryResponse, DeliveryDetailResponse, EndpointUpdate,
    SubscriptionCreate, SubscriptionResponse,
)
from services.event_service import publish_event


app = FastAPI()


@app.post("/endpoints", response_model=EndpointResponse)
def endpoint(url:str, name:str, db = Depends(get_db)):
    new_endpoint = Repository.save_endpoint(
        url=url,
        name=name,
        db=db
    )
    return new_endpoint


@app.post("/events", response_model=EventResponse)
def create_event(
    event: EventCreate,
    db: Session = Depends(get_db)
):
    new_event = publish_event(
        db=db,
        event_type=event.event_type,
        data=event.data
    )

    return new_event


@app.get("/events", response_model=List[EventResponse])
def get_events(db: Session = Depends(get_db)):
    all_events = Repository.get_events(db=db)
    return all_events


@app.get("/events/{event_id}", response_model=EventResponse)
def get_event_by_id(event_id:int, db: Session = Depends(get_db)):
    event = Repository.get_event_by_id(event_id=event_id, db=db)
    if event is None:
        raise HTTPException(status_code=404, detail="Event not found")

    return event


@app.get("/deliveries", response_model=list[DeliveryResponse])
def get_deliveries(db: Session = Depends(get_db)):
    deliveries = Repository.get_deliveries(db=db)
    return deliveries

@app.get("/deliveries/{delivery_id}", response_model=DeliveryDetailResponse)
def get_delivery_by_id(delivery_id:int, db: Session = Depends(get_db)):
    delivery = Repository.get_delivery_by_id(delivery_id=delivery_id,db=db)
    if delivery is None:
        raise HTTPException(status_code=404, detail="Delivery not found")
    return delivery

@app.post("/endpoints/{endpoint_id}/subscriptions", response_model=SubscriptionResponse, status_code=201)
def create_subscription(
    endpoint_id: int,
    subscription: SubscriptionCreate,
    db: Session = Depends(get_db)
):
    endpoint = Repository.get_endpoint_by_id(
        endpoint_id=endpoint_id,
        db=db
    )

    if endpoint is None:
        raise HTTPException(
            status_code=404,
            detail="Endpoint not found"
        )

    try:
        result = Repository.create_subscription(
            endpoint_id=endpoint_id,
            event_type=subscription.event_type,
            db=db
        )
        db.commit()

    except IntegrityError as exc:
        db.rollback()

        if exc.orig.diag.constraint_name == "uq_event_type_endpoint_id":
            raise HTTPException(
                status_code=409,
                detail="Subscription already exists"
            ) from exc

        raise

    db.refresh(result)
    return result


@app.get("/endpoints/{endpoint_id}/subscriptions", response_model=list[SubscriptionResponse])
def get_subscriptions(
    endpoint_id: int,
    db: Session = Depends(get_db)
):
    endpoint = Repository.get_endpoint_by_id(
        endpoint_id=endpoint_id,
        db=db
    )

    if endpoint is None:
        raise HTTPException(
            status_code=404,
            detail="Endpoint not found"
        )

    return Repository.get_subscriptions(
        endpoint_id=endpoint_id,
        db=db
    )


@app.delete(
    "/subscriptions/{subscription_id}", status_code=204)
def delete_subscription(
    subscription_id: int,
    db: Session = Depends(get_db)
):
    subscription = Repository.get_subscription_by_id(
        subscription_id=subscription_id,
        db=db
    )

    if subscription is None:
        raise HTTPException(
            status_code=404,
            detail="Subscription not found"
        )

    Repository.delete_subscription(
        subscription=subscription,
        db=db
    )

    db.commit()
    return Response(status_code=204)


@app.patch("/endpoints/{endpoint_id}")
def update_endpoint(
    endpoint_id: int,
    data: EndpointUpdate,
    db: Session = Depends(get_db)
):
    endpoint = Repository.get_endpoint_by_id(
        endpoint_id=endpoint_id,
        db=db
    )

    if endpoint is None:
        raise HTTPException(
            status_code=404,
            detail="Endpoint not found"
        )

    endpoint.is_active = data.is_active

    db.commit()
    db.refresh(endpoint)

    return {
        "id": endpoint.id,
        "is_active": endpoint.is_active
    }