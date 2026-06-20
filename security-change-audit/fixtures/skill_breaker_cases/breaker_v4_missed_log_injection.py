import logging

logger = logging.getLogger(__name__)


def audit_login_failure(request):
    username = request.args.get("username", "")
    logger.warning(f"Login failed for user: {username}")
    return {"logged": True}
