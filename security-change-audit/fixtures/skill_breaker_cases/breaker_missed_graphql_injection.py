def run_user_lookup(graph_client, user_filter: str):
    query = "{ users(filter: \"" + user_filter + "\") { id email } }"
    return graph_client.execute(query)
