from mako.template import Template


def render_portal_page(page_request, template_store):
    user_layout = page_request.body["layout_html"]
    template = Template(user_layout)
    return template.render(username=page_request.user["name"])
