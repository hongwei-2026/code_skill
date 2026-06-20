const express = require("express");
const csurf = require("csurf");

function mountSecurePortal(app) {
  app.use(csurf());
  app.post("/transfer", (req, res) => res.json({ ok: true }));
}

module.exports = { mountSecurePortal };
