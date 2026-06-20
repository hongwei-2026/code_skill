def get_order_detail(api_context, order_repo):
    tenant_id = api_context.user["tenant_id"]
    order_id = api_context.query_params["order_id"]
    order = order_repo.find_by_id(order_id)
    return {
        "tenant_id": tenant_id,
        "order": order,
    }


def download_payment_receipt(api_context, receipt_repo):
    receipt_id = api_context.query_params["receipt_id"]
    receipt = receipt_repo.find_receipt(receipt_id)
    return receipt["content"]
