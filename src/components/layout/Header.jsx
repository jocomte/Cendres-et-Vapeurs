/* En-tête sur deux étages :
   1. plaque du haut : logo + pastille SO₂ + utilisateur + Quitter
   2. rail de navigation (collant en haut de l'écran sur ordinateur) */
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { LogOut } from 'lucide-react';
import Navigation from './Navigation';
import SulfurPill from './SulfurPill';
import { GearPair } from '../icons';
import { useAuth } from '../../context/AuthContext';
import { ROLE_LABEL } from '../../constants/roles';

export default function Header() {
  const { role, userName, logout } = useAuth();
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const logged = role && !['/login', '/2fa', '/inscription'].includes(pathname);

  const quit = () => {
    logout();
    navigate('/login');
  };

  return (
    <header className="site-header">
      <div className="wrap hdr">
        <Link className="brand" to={role ? '/vitrine' : '/login'} aria-label="Cendres et Vapeur, accueil">
          <GearPair />
          <span>
            <b>CENDRES &amp; VAPEUR</b>
            <small>Comptoir de la zone franche · an 12</small>
          </span>
        </Link>

        {logged && (
          <div className="hdr-right">
            <SulfurPill />
            <span className="who">
              <span className="who-name">{userName} · </span><strong>{ROLE_LABEL[role]}</strong>
            </span>
            <button type="button" className="btn ghost hdr-quit" onClick={quit} aria-label="Quitter la session">
              <LogOut size={16} aria-hidden="true" />
              <span>Quitter</span>
            </button>
          </div>
        )}
      </div>

      {logged && (
        <div className="rail">
          <nav id="nav" className="wrap" aria-label="Navigation principale">
            <Navigation />
          </nav>
        </div>
      )}
    </header>
  );
}
