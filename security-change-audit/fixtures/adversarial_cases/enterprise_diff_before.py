import requests


def push_partner_callback(callback_url: str, payload: dict) -> int:
    response = requests.post(callback_url, json=payload, timeout=3)
    return response.status_code


def process_settlement(job: dict) -> int:
    callback_url = "https://ops.example.com/internal/callback"
    payload = {"job_id": job["id"], "status": "done"}
    return push_partner_callback(callback_url, payload)
