def render_notice_mail(mail_context, template_engine):
    template_name = mail_context.payload["template_name"]
    variables = mail_context.payload["variables"]
    return template_engine.render(template_name, variables)


def render_contract_preview(preview_context, template_service):
    template_id = preview_context.payload["template_id"]
    merge_fields = preview_context.payload["merge_fields"]
    return template_service.render_preview(template_id, merge_fields)
