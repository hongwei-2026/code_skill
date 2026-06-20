function applyRuntimeOptions(baseConfig, req) {
  return Object.assign(baseConfig, req.body.options);
}

module.exports = { applyRuntimeOptions };
