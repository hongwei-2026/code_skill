const ALLOWED_REDIRECTS = new Set(["/home", "/dashboard"]);

function safeContinue(req, res) {
  const nextUrl = req.query.next;
  if (!ALLOWED_REDIRECTS.has(nextUrl)) {
    throw new Error("bad redirect");
  }
  return res.redirect(nextUrl);
}

module.exports = { safeContinue };
