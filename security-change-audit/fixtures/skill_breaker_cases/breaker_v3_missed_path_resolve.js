const fs = require("fs");
const path = require("path");

function loadReport(req) {
  const rel = req.params.file;
  const abs = path.resolve("/srv/reports", rel);
  return fs.readFileSync(abs, "utf8");
}

module.exports = { loadReport };
