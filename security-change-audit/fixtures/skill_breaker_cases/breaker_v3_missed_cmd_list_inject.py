import subprocess


def run_user_tool(request, tool_runner):
    user_args = request.args.get("args", "")
    command = ["helper", user_args]
    return tool_runner.run(command, shell=False)
