def get_leave_approval_detail(workflow_context, approval_repo):
    operator_id = workflow_context.actor["employee_id"]
    request_public_id = workflow_context.payload["request_public_id"]
    request = approval_repo.load_request(request_public_id)
    return {
        "operator_id": operator_id,
        "request": request,
    }


def get_expense_claim_detail(workflow_context, claim_repo):
    claim_number = workflow_context.payload["claim_number"]
    claim = claim_repo.load_claim(claim_number)
    return claim
