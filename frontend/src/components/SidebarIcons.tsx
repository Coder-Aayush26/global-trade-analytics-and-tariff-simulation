import { useId, type SVGProps } from 'react';

type IconProps = SVGProps<SVGSVGElement>;

const iconDefaults = (props: IconProps) => ({
  width: 18,
  height: 18,
  viewBox: '0 0 24 24',
  fill: 'none',
  stroke: 'currentColor',
  strokeWidth: 1.75,
  strokeLinecap: 'round' as const,
  strokeLinejoin: 'round' as const,
  'aria-hidden': true as const,
  ...props,
});

/** Brand emblem: meridian globe rendered with the Ember Ledger gradient. */
export function BrandMarkIcon(props: IconProps) {
  const gradId = useId();
  return (
    <svg
      width={20}
      height={20}
      viewBox="0 0 24 24"
      fill="none"
      strokeWidth={1.8}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      {...props}
    >
      <defs>
        <linearGradient id={gradId} x1="3" y1="3" x2="21" y2="21" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#ffc24b" />
          <stop offset="55%" stopColor="#ff6a1f" />
          <stop offset="100%" stopColor="#ff2e63" />
        </linearGradient>
      </defs>
      <circle cx="12" cy="12" r="9" stroke={`url(#${gradId})`} />
      <ellipse cx="12" cy="12" rx="4" ry="9" stroke={`url(#${gradId})`} />
      <path d="M3 12h18" stroke={`url(#${gradId})`} />
    </svg>
  );
}

/** Command Globe: meridian sphere framed by orbital trade arcs. */
export function CommandGlobeIcon(props: IconProps) {
  return (
    <svg {...iconDefaults(props)}>
      <circle cx="12" cy="12" r="7" />
      <ellipse cx="12" cy="12" rx="2.8" ry="7" />
      <path d="M5 12h14" />
      <path d="M16.44 2.48A10.5 10.5 0 0 1 22.14 14.72" />
      <path d="M7.56 21.52A10.5 10.5 0 0 1 1.86 9.28" />
    </svg>
  );
}

/** Dashboard: asymmetric 4-tile telemetry grid. */
export function DashboardIcon(props: IconProps) {
  return (
    <svg {...iconDefaults(props)}>
      <rect width="7" height="9" x="3" y="3" rx="1.5" />
      <rect width="7" height="5" x="14" y="3" rx="1.5" />
      <rect width="7" height="9" x="14" y="12" rx="1.5" />
      <rect width="7" height="5" x="3" y="16" rx="1.5" />
    </svg>
  );
}

/** World Map: three-panel folded cartographic map. */
export function WorldMapIcon(props: IconProps) {
  return (
    <svg {...iconDefaults(props)}>
      <polygon points="3 6 9 3 15 6 21 3 21 18 15 21 9 18 3 21" />
      <line x1="9" y1="3" x2="9" y2="18" />
      <line x1="15" y1="6" x2="15" y2="21" />
    </svg>
  );
}

/** Trade Explorer: precision search reticle inside data frame brackets. */
export function TradeExplorerIcon(props: IconProps) {
  return (
    <svg {...iconDefaults(props)}>
      <path d="M3 7V5a2 2 0 0 1 2-2h2" />
      <path d="M17 3h2a2 2 0 0 1 2 2v2" />
      <path d="M21 17v2a2 2 0 0 1-2 2h-2" />
      <path d="M7 21H5a2 2 0 0 1-2-2v-2" />
      <circle cx="11.5" cy="11.5" r="3.8" />
      <path d="m16.5 16.5-2.31-2.31" />
    </svg>
  );
}

/** Tariff History: temporal policy audit clock with rewind arc. */
export function TariffHistoryIcon(props: IconProps) {
  return (
    <svg {...iconDefaults(props)}>
      <path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8" />
      <path d="M3 3v5h5" />
      <path d="M12 7v5l3.5 2" />
    </svg>
  );
}

/** Tariff Simulator: horizontal policy & elasticity parameter sliders. */
export function SimulatorIcon(props: IconProps) {
  return (
    <svg {...iconDefaults(props)}>
      <path d="M3 5h9" />
      <circle cx="14" cy="5" r="2" />
      <path d="M16 5h5" />
      <path d="M3 12h3" />
      <circle cx="8" cy="12" r="2" />
      <path d="M10 12h11" />
      <path d="M3 19h11" />
      <circle cx="16" cy="19" r="2" />
      <path d="M18 19h3" />
    </svg>
  );
}

/** Scenario Compare: side-by-side counterfactual comparison routes. */
export function CompareIcon(props: IconProps) {
  return (
    <svg {...iconDefaults(props)}>
      <circle cx="6" cy="6" r="2.5" />
      <circle cx="18" cy="18" r="2.5" />
      <path d="M13 6h3a2 2 0 0 1 2 2v7.5" />
      <path d="m15 8-2-2 2-2" />
      <path d="M11 18H8a2 2 0 0 1-2-2V8.5" />
      <path d="m9 16 2 2-2 2" />
    </svg>
  );
}

/** Admin / DBMS / DuckDB: three-tier relational & OLAP database cylinder. */
export function DatabaseIcon(props: IconProps) {
  return (
    <svg {...iconDefaults(props)}>
      <ellipse cx="12" cy="5" rx="8.5" ry="3" />
      <path d="M3.5 12A8.5 3 0 0 0 20.5 12" />
      <path d="M3.5 5v14A8.5 3 0 0 0 20.5 19V5" />
    </svg>
  );
}
