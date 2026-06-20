def fetch_contract(api_context, contract_repo):
    contract_id = api_context.query_params["contract_id"]
    return contract_repo.get_by_key(contract_id)
