import { Link } from 'react-router-dom';
import TradeGlobe from '../components/TradeGlobe';

const stats: [string, string, string][] = [
  ['30', 'Economies', 'lime'], ['13', 'Relational tables', 'saffron'], ['ε', 'Elasticity-driven shocks', 'coral'],
];

export default function Home() {
  return (
    <section className="hero">
      <TradeGlobe className="hero-globe" />
      <div className="hero-copy">
        <span className="eyebrow">Global Trade · Tariff Policy Lab</span>
        <h1>Raise a wall.<br /><em>Watch the world</em> reroute.</h1>
        <p>Simulate counterfactual tariffs on real bilateral trade flows — PostgreSQL for truth, DuckDB for speed, one live globe for consequences.</p>
        <div className="hero-cta">
          <Link to="/simulator" className="btn btn-primary">Run a tariff shock →</Link>
          <Link to="/dashboard" className="btn btn-ghost">Open dashboard</Link>
        </div>
        <div className="hero-stats">
          {stats.map(([v, l, c]) => (<div key={l}><b className={'c-' + c}>{v}</b><span>{l}</span></div>))}
        </div>
      </div>
      <div className="legend"><i className="dot lime" /> trade lane <i className="dot coral" /> tariff wall · drag to spin</div>
    </section>
  );
}
