def get_budget_sheet(api_context, budget_repo):
    tenant_id = api_context.user["tenant_id"]
    budget_id = api_context.query_params["budget_id"]
    sheet = budget_repo.load_sheet(budget_id)
    if sheet["org_code"] != tenant_id:
        raise PermissionError("forbidden")
    return sheet
