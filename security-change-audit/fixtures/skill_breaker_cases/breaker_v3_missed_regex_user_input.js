function buildFilter(req) {
  const pattern = req.query.pattern;
  return new RegExp(pattern, "i");
}

module.exports = { buildFilter };
