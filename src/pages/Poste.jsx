/* Bureau de poste : formulaire de contact + aperçu de l'e-mail */
import { useRef, useState } from 'react';
import ContactForm from '../components/contact/ContactForm';
import MailPreview from '../components/contact/MailPreview';
import { useLogs } from '../context/LogContext';
import { contactService } from '../services/colonyService';
import { isMail } from '../utils/format';
import '../styles/pages/poste.css';

const EMPTY = { name: '', mail: '', subj: 'Ravitaillement', msg: '' };

export default function Poste() {
  const { addLog } = useLogs();
  const [form, setForm] = useState(EMPTY);
  const [error, setError] = useState('');
  const [sentId, setSentId] = useState(null);
  const nameRef = useRef(null);

  const change = (key, value) => setForm(f => ({ ...f, [key]: value }));

  const submit = async e => {
    e.preventDefault();
    if (!form.name.trim() || !isMail(form.mail) || form.msg.trim().length < 10) {
      setError('422 — nom, adresse valide et missive de 10 caractères minimum requis.');
      return nameRef.current.focus();
    }
    try {
      const { id } = await contactService.send(form);
      setError('');
      setSentId(id);
      addLog(form.name, `a expédié une missive : « ${form.subj} ».`);
    } catch (err) {
      setError(`${err.status} — ${err.detail}`);
    }
  };

  return (
    <section aria-labelledby="t-post">
      <p className="kicker">Formulaire de contact · SendGrid / Mailtrap</p>
      <h1 id="t-post" className="page-title">Bureau de poste</h1>
      <div className="row">
        <ContactForm form={form} onChange={change} onSubmit={submit} error={error} nameRef={nameRef} />
        <div className="col preview-col">
          <span className="lbl">Aperçu de l'e-mail formaté</span>
          <MailPreview form={form} />
          {sentId && (
            <div role="status" className="sent">202 Accepted — missive {sentId} remise au relais SendGrid.</div>
          )}
        </div>
      </div>
    </section>
  );
}
