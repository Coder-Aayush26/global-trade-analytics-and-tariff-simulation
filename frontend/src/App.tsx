import { Suspense, lazy } from 'react';
import { Routes, Route, NavLink } from 'react-router-dom';
import Home from './pages/Home';
import InteractiveBackground from './components/InteractiveBackground';
import {
  BrandMarkIcon,
  CommandGlobeIcon,
  DashboardIcon,
  WorldMapIcon,
  TradeExplorerIcon,
  TariffHistoryIcon,
  SimulatorIcon,
  CompareIcon,
  DatabaseIcon,
} from './components/SidebarIcons';

const Dashboard = lazy(() => import('./pages/Dashboard'));
const WorldMap = lazy(() => import('./pages/WorldMap'));
const TradeExplorer = lazy(() => import('./pages/TradeExplorer'));
const TariffHistory = lazy(() => import('./pages/TariffHistory'));
const Simulator = lazy(() => import('./pages/Simulator'));
const ScenarioComparison = lazy(() => import('./pages/ScenarioComparison'));
const AdminPage = lazy(() => import('./pages/AdminPage'));

export default function App() {
  return (
    <div className="app">
      {/* Interactive mouse-reactive background with subtle animated ambient mesh */}
      <InteractiveBackground />

      <nav className="sidebar">
        <div className="sidebar-brand">
          <div className="sidebar-brand-mark">
            <BrandMarkIcon />
          </div>
          <div>
            Global Trade
            <div style={{ fontSize: '0.72rem', fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.06em' }}>
              Tariff Simulator
            </div>
          </div>
        </div>

        <div className="sidebar-title">Analytics & Visuals</div>
        <NavLink to="/" end className={({ isActive }) => 'nav-link' + (isActive ? ' active' : '')}>
          <CommandGlobeIcon className="nav-icon" />
          <span>Command Globe</span>
        </NavLink>
        <NavLink to="/dashboard" className={({ isActive }) => 'nav-link' + (isActive ? ' active' : '')}>
          <DashboardIcon className="nav-icon" />
          <span>Dashboard</span>
        </NavLink>
        <NavLink to="/map" className={({ isActive }) => 'nav-link' + (isActive ? ' active' : '')}>
          <WorldMapIcon className="nav-icon" />
          <span>World Map</span>
        </NavLink>
        <NavLink to="/trade" className={({ isActive }) => 'nav-link' + (isActive ? ' active' : '')}>
          <TradeExplorerIcon className="nav-icon" />
          <span>Trade Explorer</span>
        </NavLink>

        <div className="sidebar-title" style={{ marginTop: '0.75rem' }}>Policy & Simulation</div>
        <NavLink to="/tariffs" className={({ isActive }) => 'nav-link' + (isActive ? ' active' : '')}>
          <TariffHistoryIcon className="nav-icon" />
          <span>Tariff History</span>
        </NavLink>
        <NavLink to="/simulator" className={({ isActive }) => 'nav-link' + (isActive ? ' active' : '')}>
          <SimulatorIcon className="nav-icon" />
          <span>Tariff Simulator</span>
        </NavLink>
        <NavLink to="/compare" className={({ isActive }) => 'nav-link' + (isActive ? ' active' : '')}>
          <CompareIcon className="nav-icon" />
          <span>Scenario Compare</span>
        </NavLink>

        <div className="sidebar-title" style={{ marginTop: '0.75rem' }}>System & Governance</div>
        <NavLink to="/admin" className={({ isActive }) => 'nav-link' + (isActive ? ' active' : '')}>
          <DatabaseIcon className="nav-icon" />
          <span>Admin / DBMS / DuckDB</span>
        </NavLink>
      </nav>

      <main className="main-content">
        <Suspense
          fallback={
            <div className="loading">
              <div className="loading-spinner" />
              <p>Loading view...</p>
            </div>
          }
        >
          <Routes>
            <Route path="/" element={<Home />} />
            <Route path="/dashboard" element={<Dashboard />} />
            <Route path="/map" element={<WorldMap />} />
            <Route path="/trade" element={<TradeExplorer />} />
            <Route path="/tariffs" element={<TariffHistory />} />
            <Route path="/simulator" element={<Simulator />} />
            <Route path="/compare" element={<ScenarioComparison />} />
            <Route path="/admin" element={<AdminPage />} />
          </Routes>
        </Suspense>
      </main>
    </div>
  );
}
