import logging

logger = logging.getLogger(__name__)


def audit_login_failure(request):
    username = request.args.get("username", "")
    safe = repr(username)
    logger.warning("Login failed for user: %s", safe)
    return {"logged": True}
