/* Moniteur de toxicité : qualité de l'air en temps réel */
import SulfurGauge from '../components/monitor/SulfurGauge';
import SulfurChart from '../components/monitor/SulfurChart';
import MetricCard from '../components/monitor/MetricCard';
import { useAir } from '../context/AirContext';
import { useAuth } from '../context/AuthContext';
import { useLogs } from '../context/LogContext';
import { sulfurColor } from '../utils/format';
import '../styles/pages/moniteur.css';

const OK = '#8FCB7A', WARN = '#F0A04B';

export default function Moniteur() {
  const { sulfur, hist, alert, spike, vent } = useAir();
  const { userName } = useAuth();
  const { addLog } = useLogs();
  const color = sulfurColor(sulfur, alert);

  const eruption = () => {
    spike();
    addLog(userName, 'a déclenché une simulation d’éruption.', 'alert');
  };

  // Mesures secondaires calculées à partir du soufre (comme la maquette)
  const co2 = 380 + sulfur * 3.1;
  const pm = sulfur * 0.6;
  const metrics = [
    { label: 'CO₂', value: Math.round(co2), unit: 'ppm', note: co2 > 600 ? 'Ventilation conseillée' : 'Dans la norme', color: co2 > 600 ? WARN : OK },
    { label: 'Particules PM2.5', value: pm.toFixed(0), unit: 'µg/m³', note: 'Masque recommandé au-delà de 50', color: pm > 50 ? WARN : OK },
    { label: 'Humidité', value: '64', unit: '%', note: 'Condensation dans les tuyaux du secteur 4', color: '#C9B89A' },
    { label: 'Pression chaudière', value: '5,2', unit: 'bars', note: 'Soupape tarée à 6 bars', color: OK }
  ];

  return (
    <section aria-labelledby="t-mon">
      <p className="kicker">Moniteur de toxicité · flux temps réel</p>
      <h1 id="t-mon" className="page-title">Qualité de l'air de la colonie</h1>

      <div className="row stretch">
        <div className="plate col mon-live">
          <span className="lbl">Dioxyde de soufre</span>
          <SulfurGauge sulfur={sulfur} alert={alert} color={color} />
          <div className="card-actions">
            <button type="button" className="btn" onClick={eruption}>Simuler une éruption</button>
            <button type="button" className="btn ghost" onClick={vent}>Ventiler</button>
          </div>
        </div>
        <div className="plate mon-chart">
          <div className="chart-head">
            <span className="lbl m0">60 dernières secondes</span>
            <span className="muted tiny">WS /ws/air · random.gauss() côté Python</span>
          </div>
          <SulfurChart hist={hist} color={color} sulfur={sulfur} />
        </div>
      </div>

      <div className="grid-4 metrics stagger">
        {metrics.map(m => <MetricCard key={m.label} {...m} />)}
      </div>
    </section>
  );
}
