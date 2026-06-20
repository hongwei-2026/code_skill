import urllib.request


def fetch_remote_asset(portal_request):
    target = portal_request.query_params["asset_url"]
    with urllib.request.urlopen(target) as response:
        return response.read()
