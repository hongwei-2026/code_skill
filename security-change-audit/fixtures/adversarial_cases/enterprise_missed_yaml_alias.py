from yaml import Loader as InternalYamlLoader
from yaml import load as decode_yaml


def load_tenant_policy(raw_text: str) -> dict:
    loader_type = InternalYamlLoader
    return decode_yaml(raw_text, Loader=loader_type)
