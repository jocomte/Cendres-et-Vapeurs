/* Connexion — étape 1/2 : adresse + mot de passe (+ rôle, en mode démo uniquement) */
import { useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { ROLE_LABEL } from '../constants/roles';
import { isMail } from '../utils/format';
import { USE_MOCK_AUTH } from '../config';
import { Gear } from '../components/icons';
import '../styles/pages/auth.css';

export default function Login() {
  const { email: savedEmail, requestCode, enterAsGuest } = useAuth();
  const navigate = useNavigate();
  // En mode démo l'adresse est pré-remplie ; en mode réel, chacun tape la sienne
  const [email, setEmail] = useState(USE_MOCK_AUTH ? savedEmail : '');
  const [pwd, setPwd] = useState('');
  const [demoRole, setDemoRole] = useState('admin');
  const [error, setError] = useState('');
  const [sending, setSending] = useState(false); // envoi SMTP en cours (1 à 3 s)
  const mailRef = useRef(null);
  const pwdRef = useRef(null);

  const submit = async e => {
    e.preventDefault();
    // Validation côté client (le serveur revalidera de son côté)
    if (!isMail(email)) { setError('422 — adresse invalide.'); return mailRef.current.focus(); }
    if (USE_MOCK_AUTH && pwd.length < 4) { setError('401 — mot de passe trop court (4 caractères min. pour la démo).'); return pwdRef.current.focus(); }
    if (!pwd) { setError('422 — mot de passe requis.'); return pwdRef.current.focus(); }
    setSending(true);
    try {
      await requestCode(email, pwd, demoRole);
      setError('');
      navigate('/2fa');
    } catch (err) {
      setError(`${err.status} — ${err.detail}`);
    } finally {
      setSending(false);
    }
  };

  const guest = () => {
    enterAsGuest();
    navigate('/vitrine');
  };

  return (
    <section aria-labelledby="t-login" className="row login">
      <div className="col login-intro">
        <Gear size={460} className="gear login-gear" />
        <p className="kicker">Terminal d'accès citoyen · relais 07</p>
        <h1 id="t-login" className="login-title">Le cuivre ne dort jamais.<br />Vous non plus.<span className="caret" aria-hidden="true">_</span></h1>
        <p className="muted m0 login-text">
          Comptoir de troc de la colonie : vitrine aux prix vivants, moniteur d'air, planning des quarts et télégraphe
          interne. Identification en deux temps obligatoire.
        </p>
        <div className="actions">
          <span className="chip">FastAPI · JWT</span>
          <span className="chip">2FA par e-mail (Mailtrap)</span>
          <span className="chip">4 niveaux d'accès</span>
        </div>
      </div>

      <form className="plate col login-form" onSubmit={submit} noValidate>
        <h2 className="form-title">Preuve d'identité — étape 1/2</h2>
        <div>
          <label className="lbl" htmlFor="f-mail">Adresse du citoyen</label>
          <input id="f-mail" ref={mailRef} className="fld" type="email" autoComplete="email" value={email} onChange={e => setEmail(e.target.value)} />
        </div>
        <div>
          <label className="lbl" htmlFor="f-pwd">Mot de passe</label>
          <input id="f-pwd" ref={pwdRef} className="fld" type="password" autoComplete="current-password" placeholder="••••••••" value={pwd} onChange={e => setPwd(e.target.value)} />
          <Link className="forgot" to="/mot-de-passe-oublie">Mot de passe oublié ? Se connecter avec un code</Link>
        </div>
        {/* Mode démo : on choisit son rôle. Mode réel : le rôle vient du compte côté serveur. */}
        {USE_MOCK_AUTH && (
          <div>
            <label className="lbl" htmlFor="f-role">Accréditation (démo)</label>
            <select id="f-role" className="fld" value={demoRole} onChange={e => setDemoRole(e.target.value)}>
              {['user', 'editor', 'admin'].map(r => <option key={r} value={r}>{ROLE_LABEL[r]}</option>)}
            </select>
            <p className="muted tiny m0">Mode simulé sans serveur : ce rôle n’existe que dans ce navigateur et n’ouvre aucun droit sur l’API.</p>
          </div>
        )}
        {error && <p className="err" role="alert">{error}</p>}
        <button className="btn" type="submit" disabled={sending}>
          {sending ? 'Envoi du télégramme…' : "Transmettre l'identité"}
        </button>
        {!USE_MOCK_AUTH && <p className="muted tiny m0">Un code à 6 chiffres sera envoyé par e-mail à cette adresse.</p>}
        <button className="btn ghost" type="button" onClick={guest}>Entrer en invité (lecture seule)</button>
        <p className="muted small m0 center-text">Pas encore citoyen ? <Link to="/inscription">Demander la citoyenneté</Link></p>
      </form>
    </section>
  );
}
