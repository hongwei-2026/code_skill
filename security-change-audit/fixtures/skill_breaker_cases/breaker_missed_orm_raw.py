def search_users(db, username: str):
    predicate = username
    statement = "SELECT id, email FROM users WHERE username = '" + predicate + "'"
    return db.execute(statement).fetchall()
