# Private plugins

Plugins are your own add-ons: a custom app tile, a view, a settings panel, a route that talks to something on your home network. They live in a folder **outside git**, so LifeLedger updates never touch them and they are never published. Everything is **off by default**.

## Where plugins live

| Side | Folder (first match wins) | Plugin data (backed up with the app/server data) |
|---|---|---|
| Desktop app | `LIFELEDGER_PLUGINS_DIR`, else `<app folder>/plugins/` | `<data dir>/plugins/<id>/` |
| Sync server (also serves the phone) | `SYNC_PLUGINS_DIR`, else `<server folder>/plugins/` | `<server data dir>/plugins/<id>/` |

Point both variables at the same folder if the desktop and server run on one machine. The repos gitignore `/plugins/` and every `config.env`, and `release.py` refuses to commit them. Docker: mount the folder and set `SYNC_PLUGINS_DIR` (see the commented lines in `docker-compose.yml`).

## A plugin = one folder

```
my_plugin/            # folder name = id: lowercase letters, digits, underscores
  plugin.json         # required
  desktop.js          # optional: desktop view
  mobile.js           # optional: phone view (served by the sync server)
  app_api.py          # optional: desktop backend routes   /api/plugins/<id>/*
  server_api.py       # optional: sync-server routes       /sync/v1/plugins/<id>/*
  config.env          # optional: private values (KEY=value), read only by this plugin's own Python files
```

`plugin.json` (API v1; unknown newer API numbers are skipped with a clear message):

```json
{ "id": "my_plugin", "name": "My Plugin", "icon": "🏠", "description": "One line.", "api": 1,
  "desktop": { "script": "desktop.js", "home_tile": true, "sidebar": false, "settings_panel": true },
  "mobile":  { "script": "mobile.js", "hub_tile": true },
  "app_api": "app_api.py", "server_api": "server_api.py", "server_api_auth": "session" }
```

A copy-and-edit example lives in `docs/plugins/example_hello/`.

## Turning plugins on

Settings → General & Hub → Feature Switches → **Plugins** (desktop) or Settings → **Plugins** (phone). First "Allow plugins on this device", then switch on each plugin. These switches are ordinary synced settings, so they follow you between devices. Switching a plugin off only hides it; its data folder is kept.

## UI scripts

```js
window.LL_PLUGINS.register({
  id: "my_plugin",
  render(host, ctx) { host.appendChild(ctx.h("div", { class: "card" }, "Hello")); },  // required
  renderSettings(host, ctx) { /* optional, desktop settings panel */ },
  onHide() { /* optional, view closed */ },
});
```

Use **only `ctx`** (never core globals or DOM ids), so app updates cannot break you:

| `ctx` | |
|---|---|
| `ctx.api(path, {method, body})` | your plugin's backend (`app_api.py` on desktop, `server_api.py` on the phone) |
| `ctx.serverApi(path, opts)` | desktop only: your `server_api.py`, through the existing sync relay |
| `ctx.settings.get(key, default)` / `.set(key, value)` | stored as `plugin.<id>.<key>` (synced like other settings) |
| `ctx.toast(msg, isError)`, `ctx.h(tag, attrs, ...children)`, `ctx.esc(text)` | helpers |
| `ctx.theme()`, `ctx.version`, `ctx.platform` | `"desktop"` or `"mobile"` |

A view may be re-rendered (for example after a sync), so keep state in `ctx.settings` or your backend, not only in the DOM.

**Phone scripts are public to anyone who can open `/m/`** (a `<script>` tag cannot send a login token). Never put secrets in `mobile.js` or `desktop.js`; put them in `config.env` and read them in Python.

## Backend routes

```python
def handle(method, subpath, query, body, ctx):
    return 200, {"ok": True}        # (status:int, json-able dict)
```

`ctx.config` = your `config.env`, `ctx.data_dir` = your data folder, `ctx.log` = a logger, `ctx.app_version` / `ctx.server_version`. On the server `ctx.user` = `{id, username, role, is_admin}`; routes need a signed-in user (`"server_api_auth": "admin"` for admins only). Errors in your code return a generic 500 and never reach other plugins; the details go to the local log only.

## Isolation guarantees

- Core never imports your code until plugins are on and your plugin is enabled; a broken plugin is shown as "Not usable" and skipped.
- Updates only replace tracked files, and your folder is untracked and ignored, so pulls, the in-app updater and rollbacks leave it alone.
- Plugin scripts and `config.env` are never copied into the bundled phone app (`pwa/`), and `.py`, `.env` and `plugin.json` are never served over HTTP.
