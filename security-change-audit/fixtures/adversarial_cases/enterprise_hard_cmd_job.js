const { spawnSync } = require("child_process");

function syncDepartmentShare(req) {
  const department = req.body.department;
  const command = `dir \\\\fileserver\\${department}\\shared`;
  return spawnSync("cmd.exe", ["/c", command], { encoding: "utf8" });
}

module.exports = {
  syncDepartmentShare,
};
