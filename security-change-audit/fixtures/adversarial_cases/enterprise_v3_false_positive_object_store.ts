type SecureStorage = {
  createSignedUrl: (bucket: string, key: string, expiresInSeconds: number) => Promise<string>;
};

const EXPORT_BUCKET = "tenant-exports";
const ALLOWED_EXPORTS = new Set(["monthly.csv", "summary.pdf"]);

export async function getSafeExportUrl(req: any, res: any, storage: SecureStorage) {
  const objectKey = req.query.objectKey;
  if (!ALLOWED_EXPORTS.has(objectKey)) {
    throw new Error("blocked");
  }

  const signedUrl = await storage.createSignedUrl(EXPORT_BUCKET, `public/${objectKey}`, 300);
  return res.json({ url: signedUrl });
}
