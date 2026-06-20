function issueSession(req, res) {
  const token = req.body.sessionToken;
  res.cookie("sid", token, { httpOnly: false, secure: false, sameSite: "none" });
  return res.json({ ok: true });
}

module.exports = { issueSession };
