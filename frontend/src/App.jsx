/* Déclaration des routes. Chaque page de PAGES est protégée selon son niveau. */
import { useEffect } from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';
import Layout from './components/layout/Layout';
import ProtectedRoute from './components/layout/ProtectedRoute';
import useRouteTransition from './hooks/useRouteTransition';
import { PAGES } from './constants/roles';

import Login from './pages/Login';
import TwoFactor from './pages/TwoFactor';
import Register from './pages/Register';
import ForgotPassword from './pages/ForgotPassword';
import Vitrine from './pages/Vitrine';
import Panier from './pages/Panier';
import Planning from './pages/Planning';
import Moniteur from './pages/Moniteur';
import Telegraphe from './pages/Telegraphe';
import Poste from './pages/Poste';
import Journal from './pages/Journal';
import Dashboard from './pages/Dashboard';

/* Lien entre le chemin d'une page et son composant */
const PAGE_COMPONENTS = {
  vitrine: Vitrine, panier: Panier, planning: Planning, moniteur: Moniteur,
  telegraphe: Telegraphe, poste: Poste, journal: Journal, dashboard: Dashboard
};

export default function App() {
  // Location affichée avec un temps de retard (le temps de l'écran à rouages)
  const location = useRouteTransition();

  // Titre de l'onglet du navigateur
  useEffect(() => {
    const page = PAGES.find(p => `/${p.path}` === location.pathname);
    const label = page ? page.label : location.pathname === '/inscription' ? 'Inscription' : location.pathname === '/mot-de-passe-oublie' ? 'Mot de passe oublié' : 'Connexion';
    document.title = `${label} — Cendres & Vapeur`;
  }, [location.pathname]);

  return (
    <Layout>
      {/* key = chemin : la div est recréée à chaque page → l'animation d'entrée se rejoue */}
      <div key={location.pathname} className="page-enter">
        <Routes location={location}>
          <Route path="/" element={<Navigate to="/login" replace />} />
          <Route path="/login" element={<Login />} />
          <Route path="/inscription" element={<Register />} />
          <Route path="/mot-de-passe-oublie" element={<ForgotPassword />} />
          <Route path="/2fa" element={<TwoFactor />} />
          {PAGES.map(page => {
            const Page = PAGE_COMPONENTS[page.path];
            return (
              <Route
                key={page.path}
                path={`/${page.path}`}
                element={<ProtectedRoute page={page}><Page /></ProtectedRoute>}
              />
            );
          })}
          {/* Route inconnue → vitrine (comme la maquette) */}
          <Route path="*" element={<Navigate to="/vitrine" replace />} />
        </Routes>
      </div>
    </Layout>
  );
}
