function renderPortalCard(bodyHtml: string) {
  return `<section class="tenant-card">${bodyHtml}</section>`;
}

export function renderAdminAnnouncement(req: any, res: any) {
  const announcementHtml = req.body.announcementHtml;
  return res.send(renderPortalCard(announcementHtml));
}
