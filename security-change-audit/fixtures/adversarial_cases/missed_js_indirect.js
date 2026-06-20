const childProcess = require("child_process");
const fs = require("fs");
const path = require("path");

const BASE_DIR = "/srv/uploads";

function loadProfile(req, db) {
  const selectPart = "SELECT * ";
  const fromPart = "FROM profiles";
  const sql = `${selectPart}${fromPart} WHERE id='${req.query.id}'`;
  return db.query(sql);
}

function proxyRemote(req, fetch) {
  const remote = req.body.target.trim();
  return fetch(remote);
}

function renderGreeting(req, res) {
  res.send(`<div class="welcome">${req.query.name}</div>`);
}

function readAttachment(req) {
  const targetPath = path.join(BASE_DIR, req.query.file);
  return fs.readFileSync(targetPath, "utf8");
}

function archiveFolder(req) {
  const command = `tar -czf /tmp/${req.body.name}.tgz /srv/data/${req.body.name}`;
  return childProcess.execFile("/bin/sh", ["-c", command]);
}

module.exports = {
  archiveFolder,
  loadProfile,
  proxyRemote,
  readAttachment,
  renderGreeting,
};
