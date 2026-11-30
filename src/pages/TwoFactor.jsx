/* Connexion — étape 2/2 : code à 6 chiffres reçu par e-mail */
import { useRef, useState } from 'react';
import { Link, Navigate, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { DEMO_OTP } from '../data/demo';
import { USE_MOCK } from '../config';
import '../styles/pages/auth.css';

export default function TwoFactor() {
  const { pending, role, verifyCode } = useAuth();
  const navigate = useNavigate();
  const [code, setCode] = useState('');
  const [error, setError] = useState('');
  const codeRef = useRef(null);

  // Accès direct à /2fa sans être passé par l'étape 1 → retour à la connexion.
  // (Si le code vient d'être validé, on ne redirige pas : la vitrine arrive après le loader.)
  if (!pending) return role ? null : <Navigate to="/login" replace />;

  const submit = async e => {
    e.preventDefault();
    try {
      await verifyCode(code);
      navigate('/vitrine');
    } catch (err) {
      setError(`${err.status} — ${err.detail}`);
      codeRef.current.focus();
    }
  };

  return (
    <section aria-labelledby="t-2fa" className="otp">
      <form className="plate col otp-form" onSubmit={submit} noValidate>
        <h1 id="t-2fa" className="otp-title">Preuve de citoyenneté — étape 2/2</h1>
        <p className="muted m0">
          Un télégramme à 6 chiffres vient de partir vers <strong className="otp-mail">{pending.email}</strong>. Il expire dans 5 minutes.
        </p>

        <div className="mailtrap">
          <div className="lbl">Boîte de test Mailtrap {USE_MOCK ? '(simulée)' : ''}</div>
          {USE_MOCK
            ? <>Objet : Votre code d'accès au Comptoir — <strong className="otp-code">{DEMO_OTP}</strong></>
            : 'Consultez votre boîte Mailtrap pour récupérer le code.'}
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
        <div className="actions">
          <button className="btn grow" type="submit">Vérifier</button>
          <Link className="btn ghost link-btn" to="/login">Retour</Link>
        </div>
      </form>
    </section>
  );
}
