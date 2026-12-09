/* Onglet Utilisateurs : seul un administrateur peut changer les rôles et supprimer un compte */
import { ROLE_LABEL } from '../../constants/roles';

export default function UsersPanel({ users, isAdmin, onRoleChange, onRemove, myEmail }) {
  return (
    <>
      <table className="tbl">
        <thead>
          <tr>
            <th scope="col">Citoyen</th><th scope="col">Adresse</th><th scope="col">Rôle</th><th scope="col">2FA</th><th scope="col">Dernier accès</th>{isAdmin && <th scope="col"><span className="sr">Actions</span></th>}
          </tr>
        </thead>
        <tbody>
          {users.map(u => (
            <tr key={u.id}>
              <td><strong>{u.name}</strong></td>
              <td className="muted">{u.mail}</td>
              <td>
                <select className="fld role-select" aria-label={`Rôle de ${u.name}`} disabled={!isAdmin || u.mail === myEmail} title={u.mail === myEmail ? 'Votre propre rôle ne peut pas être modifié' : undefined} value={u.role} onChange={e => onRoleChange(u, e.target.value)}>
                  {Object.entries(ROLE_LABEL).map(([r, label]) => <option key={r} value={r}>{label}</option>)}
                </select>
              </td>
              <td style={{ color: u.fa ? '#8FCB7A' : '#F0A04B' }}>{u.fa ? 'Activée' : 'Non configurée'}</td>
              <td className="muted">{u.last}</td>
              {isAdmin && (
                <td>
                  {u.mail !== myEmail && (
                    <button type="button" className="btn ghost sm danger-text" aria-label={`Supprimer le compte de ${u.name}`} onClick={() => onRemove(u)}>
                      Supprimer
                    </button>
                  )}
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
      {isAdmin
        ? <p className="muted small">Un changement de rôle ou une suppression s’applique immédiatement. Un compte qui a passé des commandes est anonymisé plutôt qu’effacé : ses factures restent.</p>
        : <p className="muted small">Seul un administrateur peut modifier les rôles ou supprimer un compte (403 sinon).</p>}
    </>
  );
}
