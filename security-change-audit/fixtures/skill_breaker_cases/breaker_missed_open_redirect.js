function continueCheckout(req, res) {
  const nextUrl = req.query.next;
  return res.redirect(nextUrl);
}

module.exports = { continueCheckout };
