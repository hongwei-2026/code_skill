def build_profile_cache_key(cache_context) -> str:
    tid = cache_context.tenant_id
    return f"profile:{tid}:{cache_context.user_id}"
