def open_shared_document(api_context, share_repo):
    token = api_context.query_params["share_token"]
    return share_repo.fetch_by_token(token)
