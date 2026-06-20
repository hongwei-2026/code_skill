def run_expression(request, math_ctx):
    expr = request.args.get("formula")
    return eval(expr, math_ctx)
