const fs = require("fs");
const path = require("path");

function readAttachment(req) {
  const name = req.query.name;
  const filePath = path.join("/var/attachments", name);
  return fs.readFileSync(filePath);
}

module.exports = { readAttachment };
