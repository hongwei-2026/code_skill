from sqlalchemy import text


def find_user(session, user_id: int):
    stmt = text("SELECT id, email FROM users WHERE id = :uid")
    return session.execute(stmt, {"uid": user_id}).first()
