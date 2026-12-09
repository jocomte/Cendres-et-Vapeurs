/* Onglet Utilisateurs : seul un administrateur peut changer les rôles */
import { ROLE_LABEL } from '../../constants/roles';

export default function UsersPanel({ users, isAdmin, onRoleChange, myEmail }) {
  return (
    <>
      <table className="tbl">
        <thead>
          <tr>
            <th scope="col">Citoyen</th><th scope="col">Adresse</th><th scope="col">Rôle</th><th scope="col">2FA</th><th scope="col">Dernier accès</th>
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
            </tr>
          ))}
        </tbody>
      </table>
      {isAdmin
        ? <p className="muted small">Le nouveau rôle s’applique à la prochaine connexion du citoyen.</p>
        : <p className="muted small">Seul un administrateur peut modifier les rôles (403 sinon).</p>}
    </>
  );
}
