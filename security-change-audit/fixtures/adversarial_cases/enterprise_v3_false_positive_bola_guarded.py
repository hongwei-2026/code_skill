def get_invoice_detail(api_context, invoice_repo):
    tenant_id = api_context.user["tenant_id"]
    invoice_id = api_context.query_params["invoice_id"]
    invoice = invoice_repo.find_by_id(invoice_id)
    if invoice["tenant_id"] != tenant_id:
        raise PermissionError("forbidden")
    return invoice


def get_receipt_detail(api_context, receipt_repo):
    tenant_id = api_context.user["tenant_id"]
    receipt_id = api_context.query_params["receipt_id"]
    receipt = receipt_repo.find_receipt(receipt_id)
    if receipt["tenant_id"] != tenant_id:
        raise PermissionError("forbidden")
    return receipt
