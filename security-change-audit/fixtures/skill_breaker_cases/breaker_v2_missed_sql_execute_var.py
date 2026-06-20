def export_table(db, table_name: str):
    table = table_name
    sql = "SELECT * FROM " + table + " LIMIT 100"
    db.execute(sql)
