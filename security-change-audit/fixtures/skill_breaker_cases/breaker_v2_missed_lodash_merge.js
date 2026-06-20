function mergePreferences(defaults, req) {
  return _.merge({}, defaults, req.body.preferences);
}

module.exports = { mergePreferences };
