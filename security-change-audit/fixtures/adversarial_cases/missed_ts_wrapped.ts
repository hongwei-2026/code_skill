import { execFileSync } from "child_process";
import { readFileSync } from "fs";
import path from "path";

const ROOT_DIR = "/srv/private";

function runSql(db: { query: (sql: string) => unknown }, sql: string) {
  return db.query(sql);
}

function shellWrap(command: string) {
  return execFileSync("/bin/sh", ["-c", command], { encoding: "utf8" });
}

export function searchUsers(req: any, db: any) {
  const pieces = ["SELECT * ", "FROM users ", `WHERE email = '${req.query.email}'`];
  return runSql(db, pieces.join(""));
}

export function previewDoc(req: any) {
  const location = path.resolve(ROOT_DIR, req.query.name);
  return readFileSync(location, "utf8");
}

export function mirrorWebhook(req: any, httpClient: { get: (url: string) => unknown }) {
  const nextHop = req.body.webhook.trim();
  return httpClient.get(nextHop);
}

export function renderCard(req: any, res: any) {
  return res.end(`<article>${req.body.html}</article>`);
}

export function backup(req: any) {
  const archiveCmd = `tar -cf /tmp/${req.body.name}.tar /srv/data/${req.body.name}`;
  return shellWrap(archiveCmd);
}
