def build_dashboard_cache_key(warm_context) -> str:
    return f"dashboard:{warm_context.region}:{warm_context.role}"


def warm_dashboard_cache(warm_context, cache_client, dashboard_repo):
    cache_key = build_dashboard_cache_key(warm_context)
    rendered = dashboard_repo.render_dashboard(
        tenant_id=warm_context.tenant_id,
        role=warm_context.role,
        region=warm_context.region,
    )
    cache_client.set(cache_key, rendered, ttl=1800)
    return cache_key
