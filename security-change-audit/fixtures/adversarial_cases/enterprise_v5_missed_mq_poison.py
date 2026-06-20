def process_billing_job(job_message, handler_registry):
    handler_name = job_message["payload"]["handler"]
    handler = handler_registry[handler_name]
    payload = job_message["payload"]["data"]
    return handler(payload)


def replay_dead_letter(message, queue_client):
    retry_topic = message["headers"]["retry-topic"]
    queue_client.publish(retry_topic, message["payload"])
