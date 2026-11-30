/* Garde de route : simule les 401 / 403 de l'API quand on tape une URL à la main.
   (Les clics dans la nav sont déjà bloqués dans Navigation.jsx.) */
import { useEffect } from 'react';
import { Navigate } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import { useUI } from '../../context/UIContext';
import { deniedError } from '../../constants/roles';

export default function ProtectedRoute({ page, children }) {
  const { role, level } = useAuth();
  const { toast } = useUI();
  const denied = Boolean(role) && level < page.level;

  useEffect(() => {
    if (!denied) return;
    const err = deniedError(page, role);
    toast(err.status, err.detail);
  }, [denied, page, role, toast]);

  if (!role) return <Navigate to="/login" replace />; // pas connecté → connexion
  if (denied) return <Navigate to="/vitrine" replace />;
  return children;
}
