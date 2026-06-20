def lookup_account(mongo, username: str):
    clause = "this.username == '" + username + "'"
    query = {"$where": clause}
    return mongo.accounts.find_one(query)
