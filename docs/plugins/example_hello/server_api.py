"""Sync-server routes: /sync/v1/plugins/example_hello/<subpath>. Runs only for signed-in users.

This is the place for talking to something on your home network: read its address from
config.env (ctx.config) so it never appears in the repo or in a browser."""


def handle(method, subpath, query, body, ctx):
    if subpath == "ping" and method == "GET":
        return 200, {"pong": True, "server_version": ctx.server_version, "user": ctx.user["username"], "note": ctx.config.get("NOTE", "")}
    return 404, {"error": "unknown route"}
