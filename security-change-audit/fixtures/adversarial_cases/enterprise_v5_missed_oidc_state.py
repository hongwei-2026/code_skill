def finish_oidc_login(auth_context, oidc_client):
    auth_code = auth_context.query["code"]
    id_token = auth_context.query.get("id_token")
    redirect_uri = auth_context.session["redirect_uri"]

    token_set = oidc_client.exchange_code(
        code=auth_code,
        redirect_uri=redirect_uri,
    )
    profile = oidc_client.parse_id_token(id_token or token_set["id_token"])
    return {
        "subject": profile["sub"],
        "email": profile["email"],
    }
