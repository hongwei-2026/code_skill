function ProfileCard({ bioHtml }) {
  return <div dangerouslySetInnerHTML={{ __html: bioHtml }} />;
}

export default ProfileCard;
