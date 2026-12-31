/* Example desktop view. Plugins talk to LifeLedger ONLY through `ctx` (never core globals). */
(function () {
  "use strict";
  window.LL_PLUGINS.register({
    id: "example_hello",

    render: function (host, ctx) {
      var out = ctx.h("pre", { class: "muted", style: { whiteSpace: "pre-wrap" } }, "Press a button.");
      var show = function (p) {
        return p.then(function (r) { out.textContent = JSON.stringify(r, null, 2); },
                      function (e) { out.textContent = "Error: " + e.message; });
      };
      host.appendChild(ctx.h("div", { class: "card" },
        ctx.h("h2", {}, "👋 " + ctx.settings.get("greeting", "Hello") + "!"),
        ctx.h("p", { class: "muted" }, "LifeLedger " + ctx.version + " · plugin API 1. This view lives in your plugins folder, not in the app."),
        ctx.h("button", { class: "btn btn-primary btn-sm", onclick: function () { show(ctx.api("ping")); } }, "Ping my local backend"),
        " ",
        ctx.h("button", { class: "btn btn-sm", onclick: function () { show(ctx.serverApi("ping")); } }, "Ping my sync server"),
        out));
    },

    renderSettings: function (host, ctx) {
      var input = ctx.h("input", { type: "text", value: ctx.settings.get("greeting", "Hello"), style: { maxWidth: "200px" } });
      input.addEventListener("change", function () { ctx.settings.set("greeting", input.value).then(function () { ctx.toast("Saved."); }); });
      host.appendChild(ctx.h("label", { class: "muted" }, "Greeting: ", input));
    },
  });
})();
