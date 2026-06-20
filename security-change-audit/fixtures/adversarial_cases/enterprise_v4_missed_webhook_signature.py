import json


def parse_partner_event(headers, body_text: str, replay_cache):
    event_id = headers["x-event-id"]
    if replay_cache.exists(event_id):
        raise ValueError("duplicate")
    replay_cache.store(event_id, ttl=300)
    return json.loads(body_text)


def accept_partner_webhook(headers, body_text: str, replay_cache):
    event = parse_partner_event(headers, body_text, replay_cache)
    if headers.get("x-event-type") != "payment.updated":
        raise ValueError("unsupported")
    return event
