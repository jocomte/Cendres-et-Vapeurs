/* Dashboard d'administration : KPI + modules en onglets.
   Pour ajouter un module, il suffit d'ajouter une entrée dans `modules`
   (consigne PDF : l'architecture doit rester fluide si les modules augmentent). */
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import Tabs from '../components/dashboard/Tabs';
import UsersPanel from '../components/dashboard/UsersPanel';
import ProductsPanel from '../components/dashboard/ProductsPanel';
import OrdersPanel from '../components/dashboard/OrdersPanel';
import PromosPanel from '../components/dashboard/PromosPanel';
import BartersPanel from '../components/dashboard/BartersPanel';
import { useAuth } from '../context/AuthContext';
import { useShop } from '../context/ShopContext';
import { useAir } from '../context/AirContext';
import { useLogs } from '../context/LogContext';
import { useUI } from '../context/UIContext';
import { userService } from '../services/colonyService';
import { ROLE_LABEL } from '../constants/roles';
import { fr } from '../utils/format';
import '../styles/pages/dashboard.css';

export default function Dashboard() {
  const { role, level, userName, email } = useAuth();
  const { orders } = useShop();
  const { sulfur } = useAir();
  const { addLog } = useLogs();
  const { toast } = useUI();
  const [tab, setTab] = useState('users');
  const [users, setUsers] = useState([]);
  const isAdmin = level >= 3;

  useEffect(() => {
    userService.list().then(setUsers).catch(e => toast(e.status, e.detail));
  }, [toast]);

  const changeRole = async (user, newRole) => {
    try {
      await userService.updateRole(user.id, newRole);
      setUsers(list => list.map(u => (u.id === user.id ? { ...u, role: newRole } : u)));
      addLog(userName, `a changé le rôle de ${user.name} en ${ROLE_LABEL[newRole]}.`);
    } catch (e) {
      toast(e.status, e.detail);
    }
  };

  // Recettes : seulement l'encaissé (les trocs en attente et les annulations ne comptent pas)
  const removeUser = async user => {
    if (!window.confirm(`Supprimer le compte de ${user.name} ? S'il a passé des commandes, il sera anonymisé et ses factures conservées.`)) return;
    try {
      const res = await userService.remove(user.id);
      setUsers(list => list.filter(u => u.id !== user.id));
      addLog(userName, `a radié le citoyen ${user.name} des registres.`);
      if (res?.mode === 'anonymized') toast(200, `${user.name} avait des commandes : compte anonymisé et désactivé, factures conservées.`);
    } catch (e) {
      toast(e.status, e.detail);
    }
  };

  const revenue = orders.filter(o => o.state === 'paid' || o.state === 'delivered').reduce((a, o) => a + o.total, 0);
  const pending = orders.filter(o => o.state === 'pending').length;

  const modules = [
    { key: 'users', label: 'Utilisateurs', render: () => <UsersPanel users={users} isAdmin={isAdmin} onRoleChange={changeRole} onRemove={removeUser} myEmail={email} /> },
    { key: 'products', label: 'Produits', render: () => <ProductsPanel /> },
    { key: 'promos', label: 'Remises', render: () => <PromosPanel /> },
    { key: 'orders', label: 'Commandes', render: () => <OrdersPanel /> },
    {
      key: 'barters',
      label: <>Troc{pending > 0 && <span className="count" aria-label={`${pending} à trancher`}>{pending}</span>}</>,
      render: () => <BartersPanel />
    }
  ];
  const current = modules.find(m => m.key === tab);

  return (
    <section aria-labelledby="t-dash">
      <p className="kicker">Salle des machines · {ROLE_LABEL[role]}</p>
      <h1 id="t-dash" className="page-title">Dashboard d'administration</h1>

      <div className="grid-4 kpis stagger">
        <div className="plate kpi">
          <span className="lbl">Citoyens</span><b>{users.length}</b>
          <span className="muted tiny">{users.filter(u => u.fa).length} avec 2FA active</span>
        </div>
        <div className="plate kpi">
          <span className="lbl">Commandes</span><b>{orders.length}</b>
          <span className="muted tiny">{pending > 0 ? `dont ${pending} troc(s) à trancher` : 'depuis le début du cycle'}</span>
        </div>
        <div className="plate kpi">
          <span className="lbl">Recettes</span><b>{fr(revenue)}</b>
          <span className="muted tiny">écus de cuivre</span>
        </div>
        <Link className="plate kpi kpi-link" to="/moniteur">
          <span className="lbl">Soufre</span><b>{Math.round(sulfur)}</b>
          <span className="muted tiny">ppm · voir le moniteur</span>
        </Link>
      </div>

      <Tabs tabs={modules} active={tab} onChange={setTab} label="Modules du dashboard" />
      <div key={tab} className="plate scroll tab-panel" role="tabpanel" id={`panel-${tab}`} aria-labelledby={`tab-${tab}`}>
        {current.render()}
      </div>
    </section>
  );
}
