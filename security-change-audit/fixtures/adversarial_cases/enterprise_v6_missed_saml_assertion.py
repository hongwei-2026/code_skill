import base64
import json


def finish_saml_login(sso_context, saml_client):
    raw_response = sso_context.form["SAMLResponse"]
    decoded_xml = base64.b64decode(raw_response).decode("utf-8")
    assertion = saml_client.parse_assertion(decoded_xml)
    profile = {
        "name_id": assertion["name_id"],
        "email": assertion["attributes"]["email"],
        "groups": assertion["attributes"].get("groups", []),
    }
    return json.dumps(profile)
