/* Example phone view. Same register() call; ctx.api goes to this plugin's server_api.py. */
(function () {
  "use strict";
  window.LL_PLUGINS.register({
    id: "example_hello",
    render: function (host, ctx) {
      var out = ctx.h("pre", { class: "muted", style: { whiteSpace: "pre-wrap" } }, "Press the button.");
      host.appendChild(ctx.h("div", { class: "card" },
        ctx.h("h2", {}, "👋 Hello from a plugin"),
        ctx.h("button", { class: "btn", onclick: function () {
          ctx.api("ping").then(function (r) { out.textContent = JSON.stringify(r, null, 2); },
                               function (e) { out.textContent = "Error: " + e.message; });
        } }, "Ping my server"),
        out));
    },
  });
})();
