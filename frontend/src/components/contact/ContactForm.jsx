/* Formulaire de contact (champs contrôlés : l'état est la seule source de vérité) */
import { CONTACT_SUBJECTS } from '../../data/demo';

export default function ContactForm({ form, onChange, onSubmit, error, nameRef }) {
  const field = key => ({ value: form[key], onChange: e => onChange(key, e.target.value) });

  return (
    <form className="plate col contact-form" onSubmit={onSubmit} noValidate>
      <div>
        <label className="lbl" htmlFor="c-name">Nom</label>
        <input id="c-name" ref={nameRef} className="fld" autoComplete="name" {...field('name')} />
      </div>
      <div>
        <label className="lbl" htmlFor="c-mail">Adresse de retour</label>
        <input id="c-mail" className="fld" type="email" autoComplete="email" {...field('mail')} />
      </div>
      <div>
        <label className="lbl" htmlFor="c-subj">Objet</label>
        <select id="c-subj" className="fld" {...field('subj')}>
          {CONTACT_SUBJECTS.map(o => <option key={o}>{o}</option>)}
        </select>
      </div>
      <div>
        <label className="lbl" htmlFor="c-msg">Missive</label>
        <textarea id="c-msg" className="fld" rows="5" {...field('msg')} />
      </div>
      {error && <p className="err" role="alert">{error}</p>}
      <button className="btn" type="submit">Expédier la missive</button>
    </form>
  );
}
