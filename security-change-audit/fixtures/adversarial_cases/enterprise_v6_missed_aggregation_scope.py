def build_cost_aggregation(analytics_context):
    requested_dimensions = analytics_context.payload["dimensions"]
    requested_filters = analytics_context.payload.get("filters", {})
    return {
        "dimensions": requested_dimensions,
        "filters": requested_filters,
        "metrics": ["employee_count", "salary_total"],
    }


def run_cost_aggregation(analytics_context, warehouse_client):
    query = build_cost_aggregation(analytics_context)
    return warehouse_client.aggregate("cost-center-rollup", query)
