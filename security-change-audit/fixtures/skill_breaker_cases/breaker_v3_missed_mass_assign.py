def apply_profile_patch(defaults, request):
    merged = {**defaults, **request.json}
    return user_repo.save(merged)
