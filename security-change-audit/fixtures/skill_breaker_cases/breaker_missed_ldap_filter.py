def lookup_directory_entry(ldap_client, username: str):
    search_filter = f"(uid={username})"
    return ldap_client.search_s("ou=people,dc=corp,dc=local", search_filter)
