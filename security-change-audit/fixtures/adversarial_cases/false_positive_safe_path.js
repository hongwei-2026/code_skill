const ALLOWLIST = new Set(["manual.pdf", "guide.txt"]);

function servePublicDoc(req, res) {
  const candidate = req.query.file;
  if (!ALLOWLIST.has(candidate)) {
    throw new Error("blocked");
  }

  return res.sendFile(req.query.file, { root: "/srv/public-docs" });
}

module.exports = {
  servePublicDoc,
};
