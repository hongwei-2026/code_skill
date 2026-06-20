function showStatus(target) {
  target.innerHTML = "<strong>System healthy</strong>";
  document.write("<p>Static help text for local preview only.</p>");
}

module.exports = {
  showStatus,
};
