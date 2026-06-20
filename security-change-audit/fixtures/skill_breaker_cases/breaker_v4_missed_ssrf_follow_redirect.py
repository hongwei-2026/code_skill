import httpx


def probe_redirect_chain(portal_request, client: httpx.Client):
    target = portal_request.query_params["probe_url"]
    return client.get(target, follow_redirects=True)
