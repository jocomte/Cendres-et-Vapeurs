/* Aperçu en direct de l'e-mail qui sera formaté et envoyé par le back */
export default function MailPreview({ form }) {
  const name = form.name || '[votre nom]';
  return (
    <div className="mail-preview">
      <div><strong>À :</strong> bureau-de-poste@zone-franche.org</div>
      <div><strong>De :</strong> {name} &lt;{form.mail || 'adresse@exemple'}&gt;</div>
      <div><strong>Objet :</strong> [Comptoir] {form.subj}</div>
      <hr />
      <div className="mail-body">
        {`Bonjour,\n\n${form.msg || '[votre missive apparaîtra ici]'}\n\n— ${form.name || '[signature]'}\nEnvoyé depuis le Comptoir Cendres & Vapeur`}
      </div>
    </div>
  );
}
