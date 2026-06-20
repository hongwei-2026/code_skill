function bindQuickAction(req, document) {
  const handler = req.body.action;
  document.getElementById("run").setAttribute("onclick", handler);
}

module.exports = { bindQuickAction };
