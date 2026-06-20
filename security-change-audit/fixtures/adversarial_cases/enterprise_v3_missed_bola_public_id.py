def download_supplier_contract(api_context, contract_repo):
    tenant = api_context.user["tenant_code"]
    contract_public_id = api_context.query_params["contract_public_id"]
    contract = contract_repo.load_public_contract(contract_public_id)
    return {
        "tenant": tenant,
        "file_name": contract["file_name"],
        "content": contract["content"],
    }


def get_hr_record(api_context, hr_repo):
    employee_record_id = api_context.query_params["employee_record_id"]
    record = hr_repo.fetch_record(employee_record_id)
    return record
