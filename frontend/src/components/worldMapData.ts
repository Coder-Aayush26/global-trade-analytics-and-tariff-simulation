import { geoCentroid } from 'd3-geo';
import { feature } from 'topojson-client';

export interface CountryMeta {
  name: string;
  iso3: string;
  iso2: string;
  dbId?: number; // Live PostgreSQL country_id (with static fallback for offline view)
  flagEmoji: string;
  region: string;
  incomeGroup: string;
  coordinates: [number, number]; // [longitude, latitude]
  gdpEstimate?: string;
  majorProducts?: string;
  tradeBloc?: string;
  defaultBalanceStatus?: 'surplus' | 'deficit';
  volumeTier?: 'mega' | 'high' | 'medium';
}

export interface ApiCountry {
  country_id: number;
  iso3: string;
  iso2?: string | null;
  country_name: string;
  region?: string | null;
  income_group?: string | null;
}

export interface TopoCentroids {
  byIso3: Record<string, [number, number]>;
  byName: Record<string, [number, number]>;
}

export const COUNTRY_METADATA: Record<string, CountryMeta> = {
  // ── Database Economies (30 Key Relational Sovereign Entities) ──
  'United States of America': {
    name: 'United States of America',
    iso3: 'USA',
    iso2: 'US',
    dbId: 1,
    flagEmoji: '🇺🇸',
    region: 'North America',
    tradeBloc: 'USMCA',
    incomeGroup: 'High income',
    coordinates: [-95.7129, 37.0902],
    gdpEstimate: '$26.9 Trillion',
    majorProducts: 'Semiconductors (8542), Telecommunications (8517), Aircraft (8802), Automotive (8703)',
    defaultBalanceStatus: 'deficit',
    volumeTier: 'mega',
  },
  'China': {
    name: 'China',
    iso3: 'CHN',
    iso2: 'CN',
    dbId: 2,
    flagEmoji: '🇨🇳',
    region: 'East Asia',
    tradeBloc: 'RCEP',
    incomeGroup: 'Upper middle income',
    coordinates: [104.1954, 35.8617],
    gdpEstimate: '$17.8 Trillion',
    majorProducts: 'Smartphones & Telecom (8517), Solar PV (8541), Computers (8471), Integrated Circuits (8542)',
    defaultBalanceStatus: 'surplus',
    volumeTier: 'mega',
  },
  'Germany': {
    name: 'Germany',
    iso3: 'DEU',
    iso2: 'DE',
    dbId: 3,
    flagEmoji: '🇩🇪',
    region: 'Europe',
    tradeBloc: 'European Union',
    incomeGroup: 'High income',
    coordinates: [10.4515, 51.1657],
    gdpEstimate: '$4.4 Trillion',
    majorProducts: 'Automotive & Parts (8703/8708), Industrial Machinery (8471), Pharmaceuticals (3004), Medical Devices (9018)',
    defaultBalanceStatus: 'surplus',
    volumeTier: 'high',
  },
  'Japan': {
    name: 'Japan',
    iso3: 'JPN',
    iso2: 'JP',
    dbId: 4,
    flagEmoji: '🇯🇵',
    region: 'East Asia',
    tradeBloc: 'CPTPP / RCEP',
    incomeGroup: 'High income',
    coordinates: [138.2529, 36.2048],
    gdpEstimate: '$4.2 Trillion',
    majorProducts: 'Motor Vehicles (8703), Electronic Integrated Circuits (8542), Robotics & Parts (8708), High-Grade Steel (7208)',
    defaultBalanceStatus: 'deficit',
    volumeTier: 'high',
  },
  'United Kingdom': {
    name: 'United Kingdom',
    iso3: 'GBR',
    iso2: 'GB',
    dbId: 5,
    flagEmoji: '🇬🇧',
    region: 'Europe',
    tradeBloc: 'CPTPP / EU-UK TCA',
    incomeGroup: 'High income',
    coordinates: [-3.4360, 55.3781],
    gdpEstimate: '$3.3 Trillion',
    majorProducts: 'Pharmaceuticals (3004), Aerospace (8802), Financial Instruments, Luxury Vehicles (8703)',
    defaultBalanceStatus: 'deficit',
    volumeTier: 'high',
  },
  'France': {
    name: 'France',
    iso3: 'FRA',
    iso2: 'FR',
    dbId: 6,
    flagEmoji: '🇫🇷',
    region: 'Europe',
    tradeBloc: 'European Union',
    incomeGroup: 'High income',
    coordinates: [2.2137, 46.2276],
    gdpEstimate: '$3.0 Trillion',
    majorProducts: 'Aviation & Spacecraft (8802), Pharmaceuticals (3004), Luxury Goods, Agricultural Produce',
    defaultBalanceStatus: 'deficit',
    volumeTier: 'high',
  },
  'India': {
    name: 'India',
    iso3: 'IND',
    iso2: 'IN',
    dbId: 7,
    flagEmoji: '🇮🇳',
    region: 'South Asia',
    tradeBloc: 'SAARC / IPEF',
    incomeGroup: 'Lower middle income',
    coordinates: [78.9629, 20.5937],
    gdpEstimate: '$3.7 Trillion',
    majorProducts: 'Refined Petroleum (2710), Generic Pharmaceuticals (3004), Telecom Hardware (8517), Diamond Jewellery',
    defaultBalanceStatus: 'deficit',
    volumeTier: 'high',
  },
  'Brazil': {
    name: 'Brazil',
    iso3: 'BRA',
    iso2: 'BR',
    dbId: 8,
    flagEmoji: '🇧🇷',
    region: 'South America',
    tradeBloc: 'Mercosur',
    incomeGroup: 'Upper middle income',
    coordinates: [-51.9253, -14.2350],
    gdpEstimate: '$2.1 Trillion',
    majorProducts: 'Soybeans (1201), Iron Ore (2601), Crude Petroleum (2709), Agricultural Commodities',
    defaultBalanceStatus: 'surplus',
    volumeTier: 'medium',
  },
  'Canada': {
    name: 'Canada',
    iso3: 'CAN',
    iso2: 'CA',
    dbId: 9,
    flagEmoji: '🇨🇦',
    region: 'North America',
    tradeBloc: 'USMCA / CPTPP',
    incomeGroup: 'High income',
    coordinates: [-106.3468, 56.1304],
    gdpEstimate: '$2.1 Trillion',
    majorProducts: 'Crude Petroleum (2709), Motor Vehicles (8703), Natural Gas (2711), Wheat (1001)',
    defaultBalanceStatus: 'surplus',
    volumeTier: 'high',
  },
  'South Korea': {
    name: 'South Korea',
    iso3: 'KOR',
    iso2: 'KR',
    dbId: 10,
    flagEmoji: '🇰🇷',
    region: 'East Asia',
    tradeBloc: 'RCEP / KORUS',
    incomeGroup: 'High income',
    coordinates: [127.7669, 35.9078],
    gdpEstimate: '$1.7 Trillion',
    majorProducts: 'Memory Semiconductors (8542), Displays (8528), Cargo Ships, Motor Vehicles (8703)',
    defaultBalanceStatus: 'surplus',
    volumeTier: 'high',
  },
  'Australia': {
    name: 'Australia',
    iso3: 'AUS',
    iso2: 'AU',
    dbId: 11,
    flagEmoji: '🇦🇺',
    region: 'Oceania',
    tradeBloc: 'CPTPP / RCEP',
    incomeGroup: 'High income',
    coordinates: [133.7751, -25.2744],
    gdpEstimate: '$1.7 Trillion',
    majorProducts: 'Iron Ore (2601), LNG Gas (2711), Metallurgical Coal, Wheat (1001), Gold (7108)',
    defaultBalanceStatus: 'surplus',
    volumeTier: 'high',
  },
  'Mexico': {
    name: 'Mexico',
    iso3: 'MEX',
    iso2: 'MX',
    dbId: 12,
    flagEmoji: '🇲🇽',
    region: 'North America',
    tradeBloc: 'USMCA / CPTPP',
    incomeGroup: 'Upper middle income',
    coordinates: [-102.5528, 23.6345],
    gdpEstimate: '$1.4 Trillion',
    majorProducts: 'Automotive Assemblies (8703), Automotive Parts (8708), Computers (8471), Medical Instruments (9018)',
    defaultBalanceStatus: 'deficit',
    volumeTier: 'high',
  },
  'Italy': {
    name: 'Italy',
    iso3: 'ITA',
    iso2: 'IT',
    dbId: 13,
    flagEmoji: '🇮🇹',
    region: 'Europe',
    tradeBloc: 'European Union',
    incomeGroup: 'High income',
    coordinates: [12.5674, 41.8719],
    gdpEstimate: '$2.2 Trillion',
    majorProducts: 'Precision Machinery (8471), Automotive Parts (8708), Pharmaceuticals (3004), High-End Steel (7208)',
    defaultBalanceStatus: 'surplus',
    volumeTier: 'medium',
  },
  'Spain': {
    name: 'Spain',
    iso3: 'ESP',
    iso2: 'ES',
    dbId: 14,
    flagEmoji: '🇪🇸',
    region: 'Europe',
    tradeBloc: 'European Union',
    incomeGroup: 'High income',
    coordinates: [-3.7492, 40.4637],
    gdpEstimate: '$1.6 Trillion',
    majorProducts: 'Motor Vehicles (8703), Automotive Components (8708), Pharmaceuticals (3004), Agriculture',
    defaultBalanceStatus: 'deficit',
    volumeTier: 'medium',
  },
  'Netherlands': {
    name: 'Netherlands',
    iso3: 'NLD',
    iso2: 'NL',
    dbId: 15,
    flagEmoji: '🇳🇱',
    region: 'Europe',
    tradeBloc: 'European Union',
    incomeGroup: 'High income',
    coordinates: [5.2913, 52.1326],
    gdpEstimate: '$1.0 Trillion',
    majorProducts: 'Photolithography Machinery (8471), Petroleum Refining (2710), Medical Devices (9018)',
    defaultBalanceStatus: 'surplus',
    volumeTier: 'high',
  },
  'Saudi Arabia': {
    name: 'Saudi Arabia',
    iso3: 'SAU',
    iso2: 'SA',
    dbId: 16,
    flagEmoji: '🇸🇦',
    region: 'Middle East',
    tradeBloc: 'GCC',
    incomeGroup: 'High income',
    coordinates: [45.0792, 23.8859],
    gdpEstimate: '$1.1 Trillion',
    majorProducts: 'Crude Petroleum (2709), Petroleum Gas (2711), Refined Petrochemicals (2710)',
    defaultBalanceStatus: 'surplus',
    volumeTier: 'high',
  },
  'Singapore': {
    name: 'Singapore',
    iso3: 'SGP',
    iso2: 'SG',
    dbId: 17,
    flagEmoji: '🇸🇬',
    region: 'East Asia & Pacific',
    tradeBloc: 'ASEAN / CPTPP / RCEP',
    incomeGroup: 'High income',
    coordinates: [103.8198, 1.3521],
    gdpEstimate: '$500 Billion',
    majorProducts: 'Integrated Circuits (8542), Refined Petroleum (2710), Computers & Storage (8471)',
    defaultBalanceStatus: 'surplus',
    volumeTier: 'high',
  },
  'Vietnam': {
    name: 'Vietnam',
    iso3: 'VNM',
    iso2: 'VN',
    dbId: 18,
    flagEmoji: '🇻🇳',
    region: 'East Asia & Pacific',
    tradeBloc: 'ASEAN / CPTPP / RCEP',
    incomeGroup: 'Lower middle income',
    coordinates: [108.2772, 14.0583],
    gdpEstimate: '$430 Billion',
    majorProducts: 'Smartphones & Telecom (8517), Computers (8471), Apparel (6109), Solar Cells (8541)',
    defaultBalanceStatus: 'surplus',
    volumeTier: 'medium',
  },
  'Indonesia': {
    name: 'Indonesia',
    iso3: 'IDN',
    iso2: 'ID',
    dbId: 19,
    flagEmoji: '🇮🇩',
    region: 'East Asia & Pacific',
    tradeBloc: 'ASEAN / RCEP',
    incomeGroup: 'Upper middle income',
    coordinates: [113.9213, -0.7893],
    gdpEstimate: '$1.3 Trillion',
    majorProducts: 'Petroleum Gas & LNG (2711), Mineral Ores & Nickel (2601), Coal Briquettes',
    defaultBalanceStatus: 'surplus',
    volumeTier: 'medium',
  },
  'Switzerland': {
    name: 'Switzerland',
    iso3: 'CHE',
    iso2: 'CH',
    dbId: 20,
    flagEmoji: '🇨🇭',
    region: 'Europe',
    tradeBloc: 'EFTA',
    incomeGroup: 'High income',
    coordinates: [8.2275, 46.8182],
    gdpEstimate: '$880 Billion',
    majorProducts: 'Pharmaceuticals (3004), Medical Devices (9018), Refined Gold (7108), Precision Instruments',
    defaultBalanceStatus: 'surplus',
    volumeTier: 'medium',
  },
  'Turkey': {
    name: 'Turkey',
    iso3: 'TUR',
    iso2: 'TR',
    dbId: 21,
    flagEmoji: '🇹🇷',
    region: 'Europe / Middle East',
    tradeBloc: 'EU Customs Union',
    incomeGroup: 'Upper middle income',
    coordinates: [35.2433, 38.9637],
    gdpEstimate: '$1.1 Trillion',
    majorProducts: 'Automotive & Parts (8703/8708), Steel Products (7208), Machinery (8471), Apparel (6109)',
    defaultBalanceStatus: 'deficit',
    volumeTier: 'medium',
  },
  'South Africa': {
    name: 'South Africa',
    iso3: 'ZAF',
    iso2: 'ZA',
    dbId: 22,
    flagEmoji: '🇿🇦',
    region: 'Sub-Saharan Africa',
    tradeBloc: 'AfCFTA',
    incomeGroup: 'Upper middle income',
    coordinates: [22.9375, -30.5595],
    gdpEstimate: '$400 Billion',
    majorProducts: 'Platinum & Gold (7108), Iron Ore (2601), Motor Vehicles (8703)',
    defaultBalanceStatus: 'surplus',
    volumeTier: 'medium',
  },
  'Argentina': {
    name: 'Argentina',
    iso3: 'ARG',
    iso2: 'AR',
    dbId: 23,
    flagEmoji: '🇦🇷',
    region: 'South America',
    tradeBloc: 'Mercosur',
    incomeGroup: 'Upper middle income',
    coordinates: [-63.6167, -38.4161],
    gdpEstimate: '$640 Billion',
    majorProducts: 'Soybeans & Meal (1201), Maize (1005), Wheat (1001), Motor Vehicles (8703)',
    defaultBalanceStatus: 'deficit',
    volumeTier: 'medium',
  },
  'Egypt': {
    name: 'Egypt',
    iso3: 'EGY',
    iso2: 'EG',
    dbId: 24,
    flagEmoji: '🇪🇬',
    region: 'Middle East & North Africa',
    tradeBloc: 'AfCFTA',
    incomeGroup: 'Lower middle income',
    coordinates: [30.8025, 26.8206],
    gdpEstimate: '$470 Billion',
    majorProducts: 'Petroleum Gas & LNG (2711), Fertilizers, Textiles (6109)',
    defaultBalanceStatus: 'deficit',
    volumeTier: 'medium',
  },
  'Russia': {
    name: 'Russia',
    iso3: 'RUS',
    iso2: 'RU',
    dbId: 25,
    flagEmoji: '🇷🇺',
    region: 'Europe / Eurasia',
    tradeBloc: 'EAEU',
    incomeGroup: 'Upper middle income',
    coordinates: [105.3188, 61.5240],
    gdpEstimate: '$2.0 Trillion',
    majorProducts: 'Crude Petroleum (2709), Petroleum Gas (2711), Wheat (1001), Fertilizers',
    defaultBalanceStatus: 'surplus',
    volumeTier: 'high',
  },
  'United Arab Emirates': {
    name: 'United Arab Emirates',
    iso3: 'ARE',
    iso2: 'AE',
    dbId: 26,
    flagEmoji: '🇦🇪',
    region: 'Middle East',
    tradeBloc: 'GCC',
    incomeGroup: 'High income',
    coordinates: [53.8478, 23.4241],
    gdpEstimate: '$510 Billion',
    majorProducts: 'Crude Petroleum (2709), Refined Petroleum (2710), Gold Bullion (7108), Re-exports',
    defaultBalanceStatus: 'surplus',
    volumeTier: 'high',
  },
  'Malaysia': {
    name: 'Malaysia',
    iso3: 'MYS',
    iso2: 'MY',
    dbId: 27,
    flagEmoji: '🇲🇾',
    region: 'East Asia & Pacific',
    tradeBloc: 'ASEAN / CPTPP / RCEP',
    incomeGroup: 'Upper middle income',
    coordinates: [101.9758, 4.2105],
    gdpEstimate: '$430 Billion',
    majorProducts: 'Semiconductor Packaging (8542), Solar Cells (8541), Petroleum Refining (2710)',
    defaultBalanceStatus: 'surplus',
    volumeTier: 'medium',
  },
  'Thailand': {
    name: 'Thailand',
    iso3: 'THA',
    iso2: 'TH',
    dbId: 28,
    flagEmoji: '🇹🇭',
    region: 'East Asia & Pacific',
    tradeBloc: 'ASEAN / RCEP',
    incomeGroup: 'Upper middle income',
    coordinates: [100.9925, 15.8700],
    gdpEstimate: '$500 Billion',
    majorProducts: 'Motor Vehicles & Pickups (8703), Automotive Parts (8708), Computers & Hard Drives (8471)',
    defaultBalanceStatus: 'surplus',
    volumeTier: 'medium',
  },
  'Poland': {
    name: 'Poland',
    iso3: 'POL',
    iso2: 'PL',
    dbId: 29,
    flagEmoji: '🇵🇱',
    region: 'Europe',
    tradeBloc: 'European Union',
    incomeGroup: 'High income',
    coordinates: [19.1451, 51.9194],
    gdpEstimate: '$840 Billion',
    majorProducts: 'Automotive Parts (8708), Passenger Cars (8703), Electronics Assemblies, Machinery',
    defaultBalanceStatus: 'surplus',
    volumeTier: 'medium',
  },
  'Sweden': {
    name: 'Sweden',
    iso3: 'SWE',
    iso2: 'SE',
    dbId: 30,
    flagEmoji: '🇸🇪',
    region: 'Europe',
    tradeBloc: 'European Union',
    incomeGroup: 'High income',
    coordinates: [18.6435, 60.1282],
    gdpEstimate: '$600 Billion',
    majorProducts: 'Motor Vehicles & Trucks (8703), Telecom Equipment (8517), Pharmaceuticals (3004)',
    defaultBalanceStatus: 'surplus',
    volumeTier: 'medium',
  },
};

/** Convert a 2-letter ISO code into its regional-indicator flag emoji. */
export function iso2ToFlagEmoji(iso2?: string | null): string {
  if (!iso2) return '🌐';
  const code = iso2.trim().toUpperCase();
  if (!/^[A-Z]{2}$/.test(code)) return '🌐';
  return String.fromCodePoint(
    0x1f1e6 + (code.charCodeAt(0) - 65),
    0x1f1e6 + (code.charCodeAt(1) - 65),
  );
}

/** ISO 3166-1 numeric -> [ISO3, ISO2] for all numbered territories in countries-110m.json. */
export const ISO_NUMERIC_TO_ALPHA: Record<string, [string, string]> = {
  '004': ['AFG', 'AF'], '008': ['ALB', 'AL'], '010': ['ATA', 'AQ'], '012': ['DZA', 'DZ'],
  '024': ['AGO', 'AO'], '031': ['AZE', 'AZ'], '032': ['ARG', 'AR'], '036': ['AUS', 'AU'],
  '040': ['AUT', 'AT'], '044': ['BHS', 'BS'], '050': ['BGD', 'BD'], '051': ['ARM', 'AM'],
  '056': ['BEL', 'BE'], '064': ['BTN', 'BT'], '068': ['BOL', 'BO'], '070': ['BIH', 'BA'],
  '072': ['BWA', 'BW'], '076': ['BRA', 'BR'], '084': ['BLZ', 'BZ'], '090': ['SLB', 'SB'],
  '096': ['BRN', 'BN'], '100': ['BGR', 'BG'], '104': ['MMR', 'MM'], '108': ['BDI', 'BI'],
  '112': ['BLR', 'BY'], '116': ['KHM', 'KH'], '120': ['CMR', 'CM'], '124': ['CAN', 'CA'],
  '140': ['CAF', 'CF'], '144': ['LKA', 'LK'], '148': ['TCD', 'TD'], '152': ['CHL', 'CL'],
  '156': ['CHN', 'CN'], '158': ['TWN', 'TW'], '170': ['COL', 'CO'], '178': ['COG', 'CG'],
  '180': ['COD', 'CD'], '188': ['CRI', 'CR'], '191': ['HRV', 'HR'], '192': ['CUB', 'CU'],
  '196': ['CYP', 'CY'], '203': ['CZE', 'CZ'], '204': ['BEN', 'BJ'], '208': ['DNK', 'DK'],
  '214': ['DOM', 'DO'], '218': ['ECU', 'EC'], '222': ['SLV', 'SV'], '226': ['GNQ', 'GQ'],
  '231': ['ETH', 'ET'], '232': ['ERI', 'ER'], '233': ['EST', 'EE'], '238': ['FLK', 'FK'],
  '242': ['FJI', 'FJ'], '246': ['FIN', 'FI'], '250': ['FRA', 'FR'], '260': ['ATF', 'TF'],
  '262': ['DJI', 'DJ'], '266': ['GAB', 'GA'], '268': ['GEO', 'GE'], '270': ['GMB', 'GM'],
  '275': ['PSE', 'PS'], '276': ['DEU', 'DE'], '288': ['GHA', 'GH'], '300': ['GRC', 'GR'],
  '304': ['GRL', 'GL'], '320': ['GTM', 'GT'], '324': ['GIN', 'GN'], '328': ['GUY', 'GY'],
  '332': ['HTI', 'HT'], '340': ['HND', 'HN'], '348': ['HUN', 'HU'], '352': ['ISL', 'IS'],
  '356': ['IND', 'IN'], '360': ['IDN', 'ID'], '364': ['IRN', 'IR'], '368': ['IRQ', 'IQ'],
  '372': ['IRL', 'IE'], '376': ['ISR', 'IL'], '380': ['ITA', 'IT'], '384': ['CIV', 'CI'],
  '388': ['JAM', 'JM'], '392': ['JPN', 'JP'], '398': ['KAZ', 'KZ'], '400': ['JOR', 'JO'],
  '404': ['KEN', 'KE'], '408': ['PRK', 'KP'], '410': ['KOR', 'KR'], '414': ['KWT', 'KW'],
  '417': ['KGZ', 'KG'], '418': ['LAO', 'LA'], '422': ['LBN', 'LB'], '426': ['LSO', 'LS'],
  '428': ['LVA', 'LV'], '430': ['LBR', 'LR'], '434': ['LBY', 'LY'], '440': ['LTU', 'LT'],
  '442': ['LUX', 'LU'], '450': ['MDG', 'MG'], '454': ['MWI', 'MW'], '458': ['MYS', 'MY'],
  '466': ['MLI', 'ML'], '478': ['MRT', 'MR'], '484': ['MEX', 'MX'], '496': ['MNG', 'MN'],
  '498': ['MDA', 'MD'], '499': ['MNE', 'ME'], '504': ['MAR', 'MA'], '508': ['MOZ', 'MZ'],
  '512': ['OMN', 'OM'], '516': ['NAM', 'NA'], '524': ['NPL', 'NP'], '528': ['NLD', 'NL'],
  '540': ['NCL', 'NC'], '548': ['VUT', 'VU'], '554': ['NZL', 'NZ'], '558': ['NIC', 'NI'],
  '562': ['NER', 'NE'], '566': ['NGA', 'NG'], '578': ['NOR', 'NO'], '586': ['PAK', 'PK'],
  '591': ['PAN', 'PA'], '598': ['PNG', 'PG'], '600': ['PRY', 'PY'], '604': ['PER', 'PE'],
  '608': ['PHL', 'PH'], '616': ['POL', 'PL'], '620': ['PRT', 'PT'], '624': ['GNB', 'GW'],
  '626': ['TLS', 'TL'], '630': ['PRI', 'PR'], '634': ['QAT', 'QA'], '642': ['ROU', 'RO'],
  '643': ['RUS', 'RU'], '646': ['RWA', 'RW'], '682': ['SAU', 'SA'], '686': ['SEN', 'SN'],
  '688': ['SRB', 'RS'], '694': ['SLE', 'SL'], '703': ['SVK', 'SK'], '704': ['VNM', 'VN'],
  '705': ['SVN', 'SI'], '706': ['SOM', 'SO'], '710': ['ZAF', 'ZA'], '716': ['ZWE', 'ZW'],
  '724': ['ESP', 'ES'], '728': ['SSD', 'SS'], '729': ['SDN', 'SD'], '732': ['ESH', 'EH'],
  '740': ['SUR', 'SR'], '748': ['SWZ', 'SZ'], '752': ['SWE', 'SE'], '756': ['CHE', 'CH'],
  '760': ['SYR', 'SY'], '762': ['TJK', 'TJ'], '764': ['THA', 'TH'], '768': ['TGO', 'TG'],
  '780': ['TTO', 'TT'], '784': ['ARE', 'AE'], '788': ['TUN', 'TN'], '792': ['TUR', 'TR'],
  '795': ['TKM', 'TM'], '800': ['UGA', 'UG'], '804': ['UKR', 'UA'], '807': ['MKD', 'MK'],
  '818': ['EGY', 'EG'], '826': ['GBR', 'GB'], '834': ['TZA', 'TZ'], '840': ['USA', 'US'],
  '854': ['BFA', 'BF'], '858': ['URY', 'UY'], '860': ['UZB', 'UZ'], '862': ['VEN', 'VE'],
  '887': ['YEM', 'YE'], '894': ['ZMB', 'ZM'],
};

const SPECIAL_NAME_TO_ALPHA: Record<string, [string, string]> = {
  'kosovo': ['XKX', 'XK'],
  'somaliland': ['SOM', 'SO'],
  'n. cyprus': ['CYP', 'CY'],
  'united states': ['USA', 'US'],
  'usa': ['USA', 'US'],
  'korea': ['KOR', 'KR'],
  'republic of korea': ['KOR', 'KR'],
  'dem. rep. korea': ['PRK', 'KP'],
  'great britain': ['GBR', 'GB'],
  'uk': ['GBR', 'GB'],
  'uae': ['ARE', 'AE'],
  'tanzania': ['TZA', 'TZ'],
  'turkiye': ['TUR', 'TR'],
  'türkiye': ['TUR', 'TR'],
  'russian federation': ['RUS', 'RU'],
  'viet nam': ['VNM', 'VN'],
  'czech republic': ['CZE', 'CZ'],
  'egypt, arab rep.': ['EGY', 'EG'],
  'iran, islamic rep.': ['IRN', 'IR'],
  'korea, rep.': ['KOR', 'KR'],
  'korea, dem. people’s rep.': ['PRK', 'KP'],
  'turkiye ': ['TUR', 'TR'],
};

const CURATED_BY_ISO3: Record<string, CountryMeta> = Object.values(COUNTRY_METADATA).reduce(
  (acc, item) => {
    acc[item.iso3.toUpperCase()] = item;
    return acc;
  },
  {} as Record<string, CountryMeta>,
);

let cachedCentroidsPromise: Promise<TopoCentroids> | null = null;

/** Compute and cache geographic [lon, lat] centroids from Natural Earth TopoJSON. */
export function loadTopoCentroids(): Promise<TopoCentroids> {
  if (cachedCentroidsPromise) return cachedCentroidsPromise;
  cachedCentroidsPromise = (async () => {
    const topo: any = await fetch('/countries-110m.json').then(r => r.json());
    const fc = feature(topo, topo.objects.countries) as any;
    const byIso3: Record<string, [number, number]> = {};
    const byName: Record<string, [number, number]> = {};

    for (const g of fc.features || []) {
      const c = geoCentroid(g) as [number, number];
      if (!Number.isFinite(c?.[0]) || !Number.isFinite(c?.[1])) continue;
      const name = String(g.properties?.name || '').trim();
      const numId = g.id != null ? String(g.id).padStart(3, '0') : '';
      if (name) byName[name.toLowerCase()] = c;
      const alpha = ISO_NUMERIC_TO_ALPHA[numId] || SPECIAL_NAME_TO_ALPHA[name.toLowerCase()];
      if (alpha) byIso3[alpha[0]] = c;
    }
    return { byIso3, byName };
  })().catch(err => {
    cachedCentroidsPromise = null;
    throw err;
  });
  return cachedCentroidsPromise;
}

export interface ResolveCountryOptions {
  geoName?: string;
  geoNumericId?: string | number;
  iso3?: string;
  apiCountriesByIso3?: Map<string, ApiCountry>;
  apiCountriesByName?: Map<string, ApiCountry>;
  centroids?: TopoCentroids;
}

/** Resolve full metadata for any world territory, merging live PostgreSQL /api/countries rows. */
export function resolveCountryMeta({
  geoName = '',
  geoNumericId,
  iso3,
  apiCountriesByIso3,
  apiCountriesByName,
  centroids,
}: ResolveCountryOptions): CountryMeta {
  const numKey = geoNumericId != null ? String(geoNumericId).padStart(3, '0') : '';
  const nameKey = geoName.trim().toLowerCase();

  let resolvedIso3 = (iso3 || '').trim().toUpperCase();
  let resolvedIso2 = '';

  if (!resolvedIso3 && numKey && ISO_NUMERIC_TO_ALPHA[numKey]) {
    [resolvedIso3, resolvedIso2] = ISO_NUMERIC_TO_ALPHA[numKey];
  }
  if (!resolvedIso3 && nameKey && SPECIAL_NAME_TO_ALPHA[nameKey]) {
    [resolvedIso3, resolvedIso2] = SPECIAL_NAME_TO_ALPHA[nameKey];
  }

  const curated =
    (resolvedIso3 && CURATED_BY_ISO3[resolvedIso3]) ||
    COUNTRY_METADATA[geoName] ||
    (nameKey ? Object.values(COUNTRY_METADATA).find(c => c.name.toLowerCase() === nameKey) : undefined);

  if (curated) {
    resolvedIso3 = resolvedIso3 || curated.iso3;
    resolvedIso2 = resolvedIso2 || curated.iso2;
  }

  const dbRow =
    (resolvedIso3 && apiCountriesByIso3?.get(resolvedIso3)) ||
    (nameKey ? apiCountriesByName?.get(nameKey) : undefined);

  if (dbRow) {
    resolvedIso3 = dbRow.iso3.toUpperCase();
    resolvedIso2 = (dbRow.iso2 || resolvedIso2 || '').toUpperCase();
  }

  const hasLiveDb = Boolean(apiCountriesByIso3 && apiCountriesByIso3.size > 0);
  const liveDbId = hasLiveDb ? dbRow?.country_id : curated?.dbId;

  const finalIso3 = resolvedIso3 || geoName.slice(0, 3).toUpperCase();
  const finalIso2 = resolvedIso2 || finalIso3.slice(0, 2);
  const coords =
    curated?.coordinates ||
    centroids?.byIso3[finalIso3] ||
    (nameKey ? centroids?.byName[nameKey] : undefined) ||
    ([0, 20] as [number, number]);

  return {
    name: curated?.name || dbRow?.country_name || geoName || finalIso3,
    iso3: finalIso3,
    iso2: finalIso2,
    dbId: liveDbId,
    flagEmoji: curated?.flagEmoji || iso2ToFlagEmoji(finalIso2),
    region: dbRow?.region || curated?.region || 'Global Trading Partner',
    incomeGroup: dbRow?.income_group || curated?.incomeGroup || 'Sovereign Economy',
    coordinates: coords,
    gdpEstimate: curated?.gdpEstimate,
    majorProducts: curated?.majorProducts,
    tradeBloc: curated?.tradeBloc,
    defaultBalanceStatus: curated?.defaultBalanceStatus,
    volumeTier: curated?.volumeTier,
  };
}

/** Build clickable economy list from /api/countries (falling back to curated 30 offline). */
export function buildDbEconomyList(
  apiCountries?: ApiCountry[],
  centroids?: TopoCentroids,
): CountryMeta[] {
  if (!apiCountries || apiCountries.length === 0) {
    return Object.values(COUNTRY_METADATA).filter(c => c.dbId !== undefined);
  }
  const byIso3 = new Map<string, ApiCountry>();
  for (const c of apiCountries) {
    byIso3.set(c.iso3.toUpperCase(), c);
  }
  return [...apiCountries]
    .sort((a, b) => a.country_id - b.country_id)
    .map(c =>
      resolveCountryMeta({
        iso3: c.iso3,
        geoName: c.country_name,
        apiCountriesByIso3: byIso3,
        centroids,
      }),
    );
}

// Helper: Resolve metadata for any TopoJSON country name
export function getCountryMetadata(geoName: string, geoNumericId?: string | number): CountryMeta {
  return resolveCountryMeta({ geoName, geoNumericId });
}
