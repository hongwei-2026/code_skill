def decode_session(token, jwt_lib):
    options = {"verify_signature": False}
    return jwt_lib.decode(token, options=options)
