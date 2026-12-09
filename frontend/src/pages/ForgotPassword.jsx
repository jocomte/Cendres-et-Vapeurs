/* Mot de passe oublié : deux options
   1. « Recevoir un code de connexion » : e-mail → code → connecté (écran /2fa)
   2. « Changer mon mot de passe »     : e-mail → code + nouveau mot de passe → retour à la connexion */
import { useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { authService } from '../services/authService';
import { isMail, passwordProblem } from '../utils/format';
import { USE_MOCK_AUTH } from '../config';
import { DEMO_OTP } from '../data/demo';
import '../styles/pages/auth.css';

const OPTIONS = [
  { key: 'code', label: 'Recevoir un code de connexion' },
  { key: 'reset', label: 'Changer mon mot de passe' }
];

export default function ForgotPassword() {
  const { requestLoginCode } = useAuth();
  const navigate = useNavigate();
  const [option, setOption] = useState('code');
  const [step, setStep] = useState(1); // option « reset » : 1 = e-mail, 2 = code + mot de passe, 3 = terminé
  const [email, setEmail] = useState('');
  const [code, setCode] = useState('');
  const [pwd, setPwd] = useState('');
  const [confirm, setConfirm] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [mode, setMode] = useState(null); // "console" si le serveur est en mode test
  const mailRef = useRef(null);
  const codeRef = useRef(null);

  const choose = key => {
    setOption(key);
    setStep(1);
    setError('');
  };

  /** Lance une action serveur avec gestion du bouton et des erreurs */
  const run = async action => {
    setBusy(true);
    setError('');
    try {
      await action();
    } catch (err) {
      setError(`${err.status} — ${err.detail}`);
    } finally {
      setBusy(false);
    }
  };

  /** Étape 1 (les deux options) : envoi du code */
  const sendCode = e => {
    e.preventDefault();
    if (!isMail(email)) { setError('422 — adresse invalide.'); mailRef.current.focus(); return; }
    run(async () => {
      if (option === 'code') {
        await requestLoginCode(email.trim());
        navigate('/2fa'); // même écran que la connexion classique
      } else {
        const res = await authService.forgotPassword(email.trim());
        setMode(res?.mode ?? null);
        setStep(2);
      }
    });
  };

  /** Étape 2 (option reset) : code + nouveau mot de passe */
  const reset = e => {
    e.preventDefault();
    if (code.length !== 6) { setError('422 — code à 6 chiffres attendu.'); codeRef.current.focus(); return; }
    const pwdError = passwordProblem(pwd);
    if (pwdError) { setError(`422 — ${pwdError}`); return; }
    if (pwd !== confirm) { setError('422 — les deux mots de passe ne correspondent pas.'); return; }
    run(async () => {
      await authService.resetPassword(email.trim(), code, pwd);
      setStep(3);
    });
  };

  return (
    <section aria-labelledby="t-forgot" className="otp">
      <div className="plate col otp-form">
        <p className="kicker">Bureau de l'état civil · relais 07</p>
        <h1 id="t-forgot" className="otp-title">Mot de passe oublié</h1>

        {/* Choix de l'option */}
        <div className="choice" role="group" aria-label="Que voulez-vous faire ?">
          {OPTIONS.map(o => (
            <button key={o.key} type="button" className={`btn ghost grow ${option === o.key ? 'on' : ''}`} aria-pressed={option === o.key} onClick={() => choose(o.key)}>
              {o.label}
            </button>
          ))}
        </div>

        {step === 1 && (
          <form className="col" onSubmit={sendCode} noValidate>
            <p className="muted m0 small">
              {option === 'code'
                ? 'Un code à 6 chiffres vous sera envoyé : il remplace le mot de passe pour cette connexion.'
                : 'Un code à 6 chiffres vous sera envoyé pour choisir un nouveau mot de passe.'}
            </p>
            <div>
              <label className="lbl" htmlFor="fp-mail">Adresse du citoyen</label>
              <input id="fp-mail" ref={mailRef} className="fld" type="email" autoComplete="email" value={email} onChange={e => setEmail(e.target.value)} />
            </div>
            {error && <p className="err" role="alert">{error}</p>}
            <button className="btn" type="submit" disabled={busy}>{busy ? 'Envoi du télégramme…' : 'Recevoir le code'}</button>
          </form>
        )}

        {step === 2 && (
          <form className="col" onSubmit={reset} noValidate>
            <div className="mailtrap">
              {USE_MOCK_AUTH ? (
                <><div className="lbl">Boîte de test (simulée)</div>Code : <strong className="otp-code">{DEMO_OTP}</strong></>
              ) : mode === 'console' ? (
                <><div className="lbl">Mode test du serveur</div>Le code est affiché dans le <strong className="otp-mail">terminal du serveur</strong>.</>
              ) : (
                <><div className="lbl">Vérifiez votre boîte mail</div>Si un compte existe pour {email}, un code vient de partir (pensez aux spams).</>
              )}
            </div>
            <div>
              <label className="lbl" htmlFor="fp-code">Code reçu</label>
              <input id="fp-code" ref={codeRef} className="fld otp-input" inputMode="numeric" maxLength={6} autoComplete="one-time-code" value={code} onChange={e => setCode(e.target.value.replace(/\D/g, '').slice(0, 6))} />
            </div>
            <div>
              <label className="lbl" htmlFor="fp-pwd">Nouveau mot de passe</label>
              <input id="fp-pwd" className="fld" type="password" autoComplete="new-password" value={pwd} onChange={e => setPwd(e.target.value)} />
            </div>
            <div>
              <label className="lbl" htmlFor="fp-confirm">Confirmation</label>
              <input id="fp-confirm" className="fld" type="password" autoComplete="new-password" value={confirm} onChange={e => setConfirm(e.target.value)} />
            </div>
            <p className="muted tiny m0">8 caractères minimum, au moins une lettre et un chiffre.</p>
            {error && <p className="err" role="alert">{error}</p>}
            <button className="btn" type="submit" disabled={busy}>{busy ? 'Enregistrement…' : 'Enregistrer le nouveau mot de passe'}</button>
          </form>
        )}

        {step === 3 && (
          <div className="col">
            <p className="ok m0" role="status">Mot de passe modifié. Vous pouvez vous connecter avec le nouveau.</p>
            <Link className="btn link-btn" to="/login">Se connecter</Link>
          </div>
        )}

        <p className="muted small m0 center-text"><Link to="/login">Retour à la connexion</Link></p>
      </div>
    </section>
  );
}
