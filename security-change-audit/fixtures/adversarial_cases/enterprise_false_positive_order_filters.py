def list_enterprise_orders(request, order_service):
    filters = {
        "tenant_id": request.args.get("tenant_id"),
        "status": request.args.get("status"),
        "page": int(request.args.get("page", "1")),
        "page_size": min(int(request.args.get("page_size", "50")), 200),
    }
    return order_service.list_orders(filters)


def export_audit_logs(request, audit_service):
    export_options = {
        "operator": request.args.get("operator"),
        "from": request.args.get("from"),
        "to": request.args.get("to"),
    }
    return audit_service.schedule_export(export_options)
