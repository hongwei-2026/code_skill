from defusedxml import ElementTree as ET


def parse_safe(xml_text: str):
    return ET.fromstring(xml_text)
