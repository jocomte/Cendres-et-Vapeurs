/* Boutons de navigation. Les pages non autorisées restent visibles (cadenas,
   bordure pointillée) ; un clic affiche un toast 401/403 et on reste sur place. */
import { NavLink } from 'react-router-dom';
import { Activity, CalendarDays, LayoutDashboard, Lock, Mail, Radio, ScrollText, ShoppingCart, Store } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useShop } from '../../context/ShopContext';
import { useUI } from '../../context/UIContext';
import { PAGES, deniedError } from '../../constants/roles';

/* Icône Lucide de chaque page */
const ICONS = {
  vitrine: Store, panier: ShoppingCart, planning: CalendarDays, moniteur: Activity,
  telegraphe: Radio, poste: Mail, journal: ScrollText, dashboard: LayoutDashboard
};

export default function Navigation() {
  const { role, level } = useAuth();
  const { cartCount } = useShop();
  const { toast } = useUI();

  return PAGES.map(page => {
    const locked = level < page.level;
    const showBadge = page.path === 'panier' && cartCount > 0;
    const Icon = locked ? Lock : ICONS[page.path];

    const onClick = e => {
      if (!locked) return;
      e.preventDefault();
      const err = deniedError(page, role);
      toast(err.status, err.detail);
    };

    return (
      <NavLink
        key={page.path}
        to={`/${page.path}`}
        onClick={onClick}
        className={`nav-btn ${locked ? 'locked' : ''}`}
      >
        <Icon size={15} strokeWidth={2} aria-hidden="true" />
        {page.label}
        {/* Texte lu par les lecteurs d'écran, invisible à l'écran (classe .sr) */}
        {locked && <span className="sr"> (verrouillé)</span>}
        {showBadge && <span className="badge" key={cartCount}>{cartCount}<span className="sr"> articles</span></span>}
      </NavLink>
    );
  });
}
