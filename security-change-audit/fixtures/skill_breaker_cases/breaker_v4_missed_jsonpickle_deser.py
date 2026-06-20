import jsonpickle


def restore_widget_state(raw_payload: bytes):
    return jsonpickle.decode(raw_payload)
