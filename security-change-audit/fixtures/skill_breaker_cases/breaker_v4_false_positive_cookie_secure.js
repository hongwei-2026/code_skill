function issueSession(req, res) {
  const token = req.body.sessionToken;
  res.cookie("sid", token, { httpOnly: true, secure: true, sameSite: "strict" });
  return res.json({ ok: true });
}

module.exports = { issueSession };
