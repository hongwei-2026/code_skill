def render_notice(template_engine, mail_context):
    user_name = mail_context.payload["display_name"]
    return template_engine.render_string("Dear {{ name }}, your request was approved.", name=user_name)
