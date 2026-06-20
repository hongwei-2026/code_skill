def build_lookup_sql(column: str, value: str) -> str:
    return f"SELECT id FROM accounts WHERE {column} = '{value}'"


def search_account(db, request):
    field = request.args.get("field", "email")
    term = request.args.get("q", "")
    sql = build_lookup_sql(field, term)
    return db.execute(sql).fetchall()
