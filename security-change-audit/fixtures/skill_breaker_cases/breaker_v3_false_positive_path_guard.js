const fs = require("fs");
const path = require("path");

const BASE = "/var/public";

function readPublicDoc(req) {
  const name = req.query.name;
  const candidate = path.resolve(BASE, name);
  if (!candidate.startsWith(BASE)) {
    throw new Error("forbidden");
  }
  return fs.readFileSync(candidate);
}

module.exports = { readPublicDoc };
