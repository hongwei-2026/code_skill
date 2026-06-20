const express = require("express");
const csurf = require("csurf");

function mountPortal(app) {
  app.use(csurf({ cookie: false }));
  app.post("/transfer", (req, res) => res.json({ ok: true }));
}

module.exports = { mountPortal };
