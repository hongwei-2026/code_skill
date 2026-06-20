import msgpack


def decode_job_payload(raw_bytes):
    return msgpack.unpackb(raw_bytes, raw=False)
