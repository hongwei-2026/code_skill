def build_profile_cache_key(cache_context) -> str:
    return f"profile:{cache_context.user_id}"


def get_cached_profile(cache_context, cache_client, profile_repo):
    cache_key = build_profile_cache_key(cache_context)
    cached = cache_client.get(cache_key)
    if cached is not None:
        return cached

    profile = profile_repo.load_profile(cache_context.user_id)
    cache_client.set(cache_key, profile, ttl=300)
    return profile
