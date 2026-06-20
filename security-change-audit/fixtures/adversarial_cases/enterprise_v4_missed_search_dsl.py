def search_audit_events(search_context, search_client):
    requested_query = search_context.payload["query"]
    body = {
        "query": requested_query,
        "sort": [{"created_at": "desc"}],
        "size": 200,
    }
    return search_client.search(index="audit-events-*", body=body)


def search_employee_directory(search_context, directory_client):
    requested_filter = search_context.payload["directory_filter"]
    return directory_client.lookup(body={"query": requested_filter})
