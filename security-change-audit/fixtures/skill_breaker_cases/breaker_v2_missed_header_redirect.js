function bounceUser(req, res) {
  const target = req.query.returnTo;
  res.setHeader("Location", target);
  res.status(302).end();
}

module.exports = { bounceUser };
