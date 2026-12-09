/* Inscription d'un nouveau citoyen → code de vérification envoyé par e-mail (étape 2 = /2fa) */
import { useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Check, X } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { isMail, passwordProblem } from '../utils/format';
import '../styles/pages/auth.css';

const EMPTY = { name: '', email: '', pwd: '', confirm: '' };

export default function Register() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState(EMPTY);
  const [error, setError] = useState('');
  const [sending, setSending] = useState(false);
  const refs = { name: useRef(null), email: useRef(null), pwd: useRef(null), confirm: useRef(null) };

  const set = key => e => {
    setForm(f => ({ ...f, [key]: e.target.value }));
    setError(''); // l'erreur disparaît dès qu'on corrige
  };

  // Règles affichées en direct sous le mot de passe
  const rules = [
    { ok: form.pwd.length >= 8, label: '8 caractères minimum' },
    { ok: /[A-Za-z]/.test(form.pwd) && /\d/.test(form.pwd), label: 'au moins une lettre et un chiffre' },
    { ok: form.pwd !== '' && form.pwd === form.confirm, label: 'confirmation identique' }
  ];

  /** Validation côté client : affiche la 1re erreur et place le focus sur le champ fautif */
  const firstError = () => {
    if (form.name.trim().length < 2) return ['name', 'nom requis (2 caractères minimum).'];
    if (!isMail(form.email)) return ['email', 'adresse invalide.'];
    const pwdError = passwordProblem(form.pwd);
    if (pwdError) return ['pwd', pwdError];
    if (form.pwd !== form.confirm) return ['confirm', 'les deux mots de passe ne correspondent pas.'];
    return null;
  };

  const submit = async e => {
    e.preventDefault();
    const problem = firstError();
    if (problem) {
      setError(`422 — ${problem[1]}`);
      refs[problem[0]].current.focus();
      return;
    }
    setSending(true);
    try {
      await register(form.name.trim(), form.email.trim(), form.pwd);
      setError('');
      navigate('/2fa');
    } catch (err) {
      setError(`${err.status} — ${err.detail}`);
    } finally {
      setSending(false);
    }
  };

  return (
    <section aria-labelledby="t-reg" className="otp">
      <form className="plate col otp-form" onSubmit={submit} noValidate>
        <p className="kicker">Bureau de l'état civil · relais 07</p>
        <h1 id="t-reg" className="otp-title">Demande de citoyenneté</h1>
        <p className="muted m0 small">Un code de vérification sera envoyé à votre adresse pour prouver qu'elle vous appartient.</p>

        <div>
          <label className="lbl" htmlFor="r-name">Nom du citoyen</label>
          <input id="r-name" ref={refs.name} className="fld" autoComplete="name" value={form.name} onChange={set('name')} />
        </div>
        <div>
          <label className="lbl" htmlFor="r-mail">Adresse e-mail</label>
          <input id="r-mail" ref={refs.email} className="fld" type="email" autoComplete="email" value={form.email} onChange={set('email')} />
        </div>
        <div>
          <label className="lbl" htmlFor="r-pwd">Mot de passe</label>
          <input id="r-pwd" ref={refs.pwd} className="fld" type="password" autoComplete="new-password" value={form.pwd} onChange={set('pwd')} aria-describedby="r-rules" />
        </div>
        <div>
          <label className="lbl" htmlFor="r-confirm">Confirmation</label>
          <input id="r-confirm" ref={refs.confirm} className="fld" type="password" autoComplete="new-password" value={form.confirm} onChange={set('confirm')} />
        </div>

        <ul id="r-rules" className="rules" aria-label="Règles du mot de passe">
          {rules.map(r => (
            <li key={r.label} className={r.ok ? 'ok' : ''}>
              {r.ok ? <Check size={14} aria-hidden="true" /> : <X size={14} aria-hidden="true" />}
              {r.label}<span className="sr">{r.ok ? ' : respecté' : ' : non respecté'}</span>
            </li>
          ))}
        </ul>

        {error && <p className="err" role="alert">{error}</p>}
        <button className="btn" type="submit" disabled={sending}>{sending ? 'Envoi du télégramme…' : 'Devenir citoyen'}</button>
        <p className="muted small m0 center-text">Déjà citoyen ? <Link to="/login">Se connecter</Link></p>
      </form>
    </section>
  );
}
