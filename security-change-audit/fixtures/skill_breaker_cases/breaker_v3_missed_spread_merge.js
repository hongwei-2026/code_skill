function applyTheme(defaults, req) {
  return { ...defaults, ...req.body.settings };
}

module.exports = { applyTheme };
