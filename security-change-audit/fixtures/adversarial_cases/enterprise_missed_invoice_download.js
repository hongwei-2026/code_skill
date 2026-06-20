const fs = require("fs");
const path = require("path");

const TENANT_ALLOWLIST = new Set(["acme", "globex", "initech"]);

function buildInvoicePath(tenantId, fileName) {
  return path.join(`/srv/tenants/${tenantId}/invoices`, fileName);
}

function downloadMonthlyInvoice(req, res) {
  const tenantId = req.user.tenantId;
  if (!TENANT_ALLOWLIST.has(tenantId)) {
    throw new Error("tenant blocked");
  }

  const targetPath = buildInvoicePath(tenantId, req.query.fileName);
  const data = fs.readFileSync(targetPath, "utf8");
  return res.type("text/csv").send(data);
}

module.exports = {
  downloadMonthlyInvoice,
};
