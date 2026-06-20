function buildView(req) {
  return _.pick(req.body, ["theme", "locale"]);
}

module.exports = { buildView };
