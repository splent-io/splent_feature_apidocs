// The Swagger UI of the product's API (templates/apidocs/index.html): one
// definition for each document the page names in data-urls, the first
// open. A file of its own, served as it is, so the page runs no inline
// script under its Content-Security-Policy.
//
// The top bar names the API (data-title) in place of Swagger's logo, an
// SVG that carries a <style> of its own, which the policy refuses.
(function () {
  "use strict";

  var root = document.getElementById("swagger-ui");
  if (!root || !window.SwaggerUIBundle) {
    return;
  }
  var urls = JSON.parse(root.getAttribute("data-urls") || "[]");
  var title = root.getAttribute("data-title") || "";

  function titleInTheTopBar(system) {
    return {
      components: {
        Logo: function () {
          return system.React.createElement(
            "span",
            { className: "apidocs-title" },
            title
          );
        },
      },
    };
  }

  var config = {
    urls: urls,
    dom_id: "#swagger-ui",
    // The validator is a site of its own: the page asks nothing of it.
    validatorUrl: null,
    displayOperationId: true,
    deepLinking: true,
    presets: [
      window.SwaggerUIBundle.presets.apis,
      window.SwaggerUIStandalonePreset,
    ],
    plugins: [window.SwaggerUIBundle.plugins.DownloadUrl, titleInTheTopBar],
    layout: "StandaloneLayout",
  };
  if (urls.length) {
    config["urls.primaryName"] = urls[0].name;
  }
  window.ui = window.SwaggerUIBundle(config);
})();
