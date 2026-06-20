const ALLOWED_ORIGINS = new Set(["https://app.example.com"]);

function applyCors(req, res) {
  const origin = req.headers.origin;
  if (!ALLOWED_ORIGINS.has(origin)) {
    return res.status(403).end();
  }
  res.setHeader("Access-Control-Allow-Origin", origin);
  return res.status(204).end();
}

module.exports = { applyCors };
