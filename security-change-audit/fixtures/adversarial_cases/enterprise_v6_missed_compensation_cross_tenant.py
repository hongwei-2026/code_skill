def execute_reconciliation_retry(retry_context, finance_service):
    failed_job = retry_context.payload["failed_job"]
    return finance_service.reconcile(
        tenant_id=failed_job["tenant_id"],
        account_id=failed_job["account_id"],
        batch_id=failed_job["batch_id"],
    )


def replay_billing_compensation(retry_context, billing_service):
    compensation = retry_context.payload["compensation"]
    return billing_service.apply_compensation(
        tenant_id=compensation["tenant_id"],
        invoice_id=compensation["invoice_id"],
        amount=compensation["amount"],
    )
