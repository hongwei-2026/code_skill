"""Before version — user service API (fixture)."""

def get_user(user_id: int) -> dict:
    return {"id": user_id, "name": "demo"}


def list_users(limit: int = 10) -> list:
    return []


class UserService:
    def create(self, name: str) -> dict:
        return {"name": name}
