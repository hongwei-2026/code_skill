import xml.etree.ElementTree as ET


def parse_partner_payload(payload):
    user_xml = payload["document"]
    return ET.fromstring(user_xml)
