def build_query(filters):
    return "SELECT * FROM accounts WHERE status = '" + filters["status"] + "'"


def list_accounts(request, conn):
    filters = {"status": request.args["status"]}
    sql = build_query(filters)
    return conn.execute(sql).fetchall()
