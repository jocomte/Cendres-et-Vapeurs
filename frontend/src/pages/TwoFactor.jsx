/* Connexion — étape 2/2 : code à 6 chiffres reçu par e-mail */
import { useEffect, useRef, useState } from 'react';
import { Link, Navigate, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { DEMO_OTP } from '../data/demo';
import { USE_MOCK_AUTH } from '../config';
import '../styles/pages/auth.css';

const COOLDOWN = 30; // secondes avant de pouvoir redemander un code (identique au serveur)

export default function TwoFactor() {
  const { pending, role, verifyCode, resendCode } = useAuth();
  const navigate = useNavigate();
  const [code, setCode] = useState('');
  const [error, setError] = useState('');
  const [info, setInfo] = useState('');
  const [busy, setBusy] = useState(false);
  const [wait, setWait] = useState(COOLDOWN);
  const codeRef = useRef(null);

  // Compte à rebours du bouton « Renvoyer le code »
  useEffect(() => {
    if (wait <= 0) return undefined;
    const id = setTimeout(() => setWait(w => w - 1), 1000);
    return () => clearTimeout(id);
  }, [wait]);

  // Accès direct à /2fa sans être passé par l'étape 1 → retour à la connexion.
  // (Si le code vient d'être validé, on ne redirige pas : la vitrine arrive après le loader.)
  if (!pending) return role ? null : <Navigate to="/login" replace />;

  const submit = async e => {
    e.preventDefault();
    setBusy(true);
    try {
      await verifyCode(code);
      navigate('/vitrine');
    } catch (err) {
      setError(`${err.status} — ${err.detail}`);
      setInfo('');
      codeRef.current.focus();
    } finally {
      setBusy(false);
    }
  };

  const resend = async () => {
    try {
      await resendCode();
      setError('');
      setInfo('Nouveau télégramme envoyé. Seul le dernier code est valable.');
      setCode('');
      setWait(COOLDOWN);
    } catch (err) {
      setError(`${err.status} — ${err.detail}`);
    }
  };

  return (
    <section aria-labelledby="t-2fa" className="otp">
      <form className="plate col otp-form" onSubmit={submit} noValidate>
        <h1 id="t-2fa" className="otp-title">{pending.isNew ? 'Vérification de l’adresse' : pending.viaCode ? 'Code de connexion' : 'Preuve de citoyenneté'} — étape 2/2</h1>
        <p className="muted m0">
          {pending.viaCode ? 'Si un compte existe avec cette adresse, un' : pending.isNew ? 'Si cette adresse n’a pas encore de compte, un' : 'Un'} télégramme à 6 chiffres vient de partir vers <strong className="otp-mail">{pending.email}</strong>. Il expire dans 5 minutes.
        </p>

        <div className="mailtrap">
          {USE_MOCK_AUTH ? (
            <>
              <div className="lbl">Boîte de test Mailtrap (simulée)</div>
              Objet : Votre code d'accès au Comptoir — <strong className="otp-code">{DEMO_OTP}</strong>
            </>
          ) : pending.mode === 'console' ? (
            <>
              <div className="lbl">Mode test du serveur</div>
              Gmail n'est pas encore configuré : le code est affiché dans le <strong className="otp-mail">terminal du serveur</strong> (celui qui lance uvicorn).
            </>
          ) : (
            <>
              <div className="lbl">Vérifiez votre boîte mail</div>
              Objet : « Votre code d'accès au Comptoir ». Pensez à regarder dans les spams ou l'onglet Promotions.
            </>
          )}
        </div>

        <div>
          <label className="lbl" htmlFor="f-code">Code reçu</label>
          <input
            id="f-code"
            ref={codeRef}
            className="fld otp-input"
            inputMode="numeric"
            maxLength={6}
            autoComplete="one-time-code"
            value={code}
            onChange={e => setCode(e.target.value.replace(/\D/g, '').slice(0, 6))} // chiffres uniquement
          />
        </div>
        {error && <p className="err" role="alert">{error}</p>}
        {info && <p className="ok tiny m0" role="status">{info}</p>}
        <div className="actions">
          <button className="btn grow" type="submit" disabled={busy || code.length !== 6}>{busy ? 'Vérification…' : 'Vérifier'}</button>
          <Link className="btn ghost link-btn" to="/login">Retour</Link>
        </div>
        <button type="button" className="resend" onClick={resend} disabled={wait > 0}>
          {wait > 0 ? `Renvoyer le code (${wait} s)` : 'Je n’ai rien reçu — renvoyer le code'}
        </button>
      </form>
    </section>
  );
}
