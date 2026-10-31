// The Swagger UI the feature's page loads, from swagger-ui-dist: its own
// prebuilt bundle, preset and stylesheet, copied into assets/dist as they
// are. They are built already, so they are not minified again (minimized),
// and the files served are the package's, byte for byte. The page's script
// is assets/js/apidocs.js, served as it is, so the feature has no entry of
// its own (splent.entries).
const CopyPlugin = require("copy-webpack-plugin");

// What __init__.py's SWAGGER_UI names.
const FILES = ["swagger-ui-bundle.js", "swagger-ui-standalone-preset.js", "swagger-ui.css"];

module.exports = {
  plugins: [
    new CopyPlugin({
      patterns: FILES.map((file) => ({
        from: `node_modules/swagger-ui-dist/${file}`,
        info: { minimized: true },
      })),
    }),
  ],
};
