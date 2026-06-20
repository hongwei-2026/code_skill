"""After version — breaking rename + new route (fixture)."""

from flask import Flask

app = Flask(__name__)


@app.route("/api/v2/users")
def fetch_users():
    return []


def get_user_by_id(user_id: int, include_meta: bool = False) -> dict:
    return {"id": user_id, "name": "demo", "meta": {} if include_meta else None}


class UserService:
    def create_user(self, name: str, email: str) -> dict:
        return {"name": name, "email": email}
