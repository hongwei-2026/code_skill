function renderCustomPage(req, res) {
  const tpl = req.body.template;
  const html = ejs.render(tpl, { user: req.user });
  return res.send(html);
}

module.exports = { renderCustomPage };
