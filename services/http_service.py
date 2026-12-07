import httpx
from models import Event, Endpoint


async def send_event(event: Event, endpoint: Endpoint, client: httpx.AsyncClient) -> httpx.Response:
    payload = {
        "event_type": event.event_type,
        "data": event.data
    }

    response = await client.post(
        url=endpoint.url,
        json=payload,
        timeout=10.0
    )

    response.raise_for_status()

    return response