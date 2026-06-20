def approve_purchase_request(approval_context, approval_repo):
    acting_user_id = approval_context.actor["user_id"]
    request_id = approval_context.payload["request_id"]
    delegate_for = approval_context.payload.get("delegate_for")

    request = approval_repo.load_request(request_id)
    approver_id = delegate_for or acting_user_id
    approval_repo.mark_approved(request["id"], approver_id)
    return {
        "request_id": request["id"],
        "approved_by": approver_id,
    }
