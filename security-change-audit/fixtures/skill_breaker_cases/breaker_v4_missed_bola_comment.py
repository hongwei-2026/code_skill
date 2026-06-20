def read_thread_comment(api_context, comment_repo):
    comment_id = api_context.query_params["comment_id"]
    return comment_repo.get_comment(comment_id)
