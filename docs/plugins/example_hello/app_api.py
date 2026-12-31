"""Desktop backend routes: /api/plugins/example_hello/<subpath>. handle() must return (status, dict)."""


def handle(method, subpath, query, body, ctx):
    if subpath == "ping" and method == "GET":
        # ctx.config = values from this folder's config.env (never sent to a browser)
        return 200, {"pong": True, "app_version": ctx.app_version, "note": ctx.config.get("NOTE", "")}
    if subpath == "echo" and method == "POST":
        return 200, {"you_sent": body}
    return 404, {"error": "unknown route"}
