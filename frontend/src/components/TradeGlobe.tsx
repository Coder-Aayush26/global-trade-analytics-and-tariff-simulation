import { useEffect, useRef } from 'react';
import * as THREE from 'three';
import { feature } from 'topojson-client';
import { geoEquirectangular, geoPath } from 'd3-geo';
import { COUNTRY_METADATA } from './worldMapData';

/** Ember Ledger globe: dotted land, molten atmosphere, live trade-lane arcs. */
const R = 1.6;
const ll = (lon: number, lat: number, r = R) => {
  const phi = ((90 - lat) * Math.PI) / 180, th = ((lon + 180) * Math.PI) / 180;
  return new THREE.Vector3(-r * Math.sin(phi) * Math.cos(th), r * Math.cos(phi), r * Math.sin(phi) * Math.sin(th));
};
const LANES: [string, string, 'trade' | 'tariff'][] = [
  ['CHN', 'USA', 'tariff'], ['USA', 'CHN', 'trade'], ['DEU', 'USA', 'trade'], ['IND', 'ARE', 'trade'],
  ['JPN', 'USA', 'trade'], ['BRA', 'CHN', 'trade'], ['CHN', 'DEU', 'trade'], ['MEX', 'USA', 'trade'],
  ['KOR', 'CHN', 'trade'], ['IND', 'GBR', 'trade'], ['AUS', 'CHN', 'trade'], ['ZAF', 'IND', 'trade'],
];

let cachedLandDots: Promise<THREE.Vector3[]> | null = null;

function landDots(): Promise<THREE.Vector3[]> {
  if (cachedLandDots) return cachedLandDots;
  cachedLandDots = (async () => {
    const topo: any = await fetch('/countries-110m.json').then(r => r.json());
    const land = feature(topo, topo.objects.countries) as any;
    const W = 720, H = 360;
    const c = document.createElement('canvas'); c.width = W; c.height = H;
    const g = c.getContext('2d')!;
    const proj = geoEquirectangular().scale(W / (2 * Math.PI)).translate([W / 2, H / 2]);
    g.fillStyle = '#fff'; g.beginPath(); geoPath(proj, g)(land); g.fill();
    const px = g.getImageData(0, 0, W, H).data, pts: THREE.Vector3[] = [];
    const N = 16000, ga = Math.PI * (3 - Math.sqrt(5));
    for (let i = 0; i < N; i++) {
      const y = 1 - (i / (N - 1)) * 2, rr = Math.sqrt(1 - y * y), t = ga * i;
      const lat = (Math.asin(y) * 180) / Math.PI;
      const lon = (Math.atan2(Math.sin(t) * rr, Math.cos(t) * rr) * 180) / Math.PI;
      const x = Math.min(W - 1, Math.max(0, Math.floor(((lon + 180) / 360) * W)));
      const yy = Math.min(H - 1, Math.max(0, Math.floor(((90 - lat) / 180) * H)));
      if (px[(yy * W + x) * 4 + 3] > 20) pts.push(ll(lon, lat, R * 1.002));
    }
    return pts;
  })().catch(err => {
    cachedLandDots = null;
    throw err;
  });
  return cachedLandDots;
}

export default function TradeGlobe({ className = '' }: { className?: string }) {
  const host = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = host.current!; let raf = 0, dead = false;
    const scene = new THREE.Scene();
    const cam = new THREE.PerspectiveCamera(38, 1, 0.1, 50); cam.position.set(0, 0.5, 5.6);
    const ren = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    ren.setPixelRatio(Math.min(devicePixelRatio, 2)); el.appendChild(ren.domElement);
    const globe = new THREE.Group(); scene.add(globe); globe.rotation.set(0.35, -1.9, 0);

    globe.add(new THREE.Mesh(new THREE.SphereGeometry(R, 64, 64),
      new THREE.MeshBasicMaterial({ color: 0x140812 })));
    // molten atmosphere (fresnel)
    scene.add(new THREE.Mesh(new THREE.SphereGeometry(R * 1.2, 64, 64), new THREE.ShaderMaterial({
      transparent: true, side: THREE.BackSide, blending: THREE.AdditiveBlending, depthWrite: false,
      vertexShader: 'varying vec3 n;void main(){n=normalize(normalMatrix*normal);gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
      fragmentShader: 'varying vec3 n;void main(){float i=pow(.72-dot(n,vec3(0,0,1.)),3.);gl_FragColor=vec4(1.,.36,.12,1.)*i*1.6;}',
    })));
    // starfield of embers
    const st = new Float32Array(900);
    for (let i = 0; i < 900; i += 3) { const v = new THREE.Vector3().randomDirection().multiplyScalar(8 + Math.random() * 8); st.set([v.x, v.y, v.z], i); }
    const sg = new THREE.BufferGeometry(); sg.setAttribute('position', new THREE.BufferAttribute(st, 3));
    scene.add(new THREE.Points(sg, new THREE.PointsMaterial({ color: 0xffc24b, size: 0.03, transparent: true, opacity: 0.6 })));

    landDots().then(p => {
      if (dead) return;
      const g = new THREE.BufferGeometry().setFromPoints(p);
      globe.add(new THREE.Points(g, new THREE.PointsMaterial({ color: 0xffb066, size: 0.017, transparent: true, opacity: 0.95 })));
    });

    // trade lanes
    const byIso = (iso: string) => Object.values(COUNTRY_METADATA).find(c => c.iso3 === iso);
    const pulses: { m: THREE.Mesh; curve: THREE.QuadraticBezierCurve3; t: number; s: number }[] = [];
    LANES.forEach(([a, b, kind], i) => {
      const A = byIso(a), B = byIso(b); if (!A || !B) return;
      const p0 = ll(...A.coordinates), p1 = ll(...B.coordinates);
      const mid = p0.clone().add(p1).multiplyScalar(0.5).normalize().multiplyScalar(R + p0.distanceTo(p1) * 0.45);
      const curve = new THREE.QuadraticBezierCurve3(p0, mid, p1);
      const col = kind === 'tariff' ? 0xff2e63 : 0xc8ff3a;
      globe.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(curve.getPoints(60)),
        new THREE.LineBasicMaterial({ color: col, transparent: true, opacity: kind === 'tariff' ? 0.9 : 0.4 })));
      const m = new THREE.Mesh(new THREE.SphereGeometry(kind === 'tariff' ? 0.035 : 0.022, 12, 12), new THREE.MeshBasicMaterial({ color: col }));
      globe.add(m); pulses.push({ m, curve, t: i / LANES.length, s: 0.0025 + Math.random() * 0.002 });
      [p0, p1].forEach(p => { const d = new THREE.Mesh(new THREE.SphereGeometry(0.028, 10, 10), new THREE.MeshBasicMaterial({ color: 0xffc24b })); d.position.copy(p); globe.add(d); });
    });

    // interaction: drag w/ inertia + pointer parallax
    let drag = false, lx = 0, ly = 0, vx = 0, vy = 0.0016, px = 0, py = 0;
    const down = (e: PointerEvent) => { drag = true; lx = e.clientX; ly = e.clientY; };
    const up = () => { drag = false; };
    const move = (e: PointerEvent) => {
      const r = el.getBoundingClientRect(); px = (e.clientX - r.left) / r.width - 0.5; py = (e.clientY - r.top) / r.height - 0.5;
      if (!drag) return; vx = (e.clientX - lx) * 0.005; vy = (e.clientY - ly) * 0.003; lx = e.clientX; ly = e.clientY;
    };
    el.addEventListener('pointerdown', down); addEventListener('pointerup', up); addEventListener('pointermove', move);
    const fit = () => { const w = el.clientWidth, h = el.clientHeight; ren.setSize(w, h); cam.aspect = w / h; cam.updateProjectionMatrix(); };
    fit(); const ro = new ResizeObserver(fit); ro.observe(el);

    const loop = () => {
      raf = requestAnimationFrame(loop);
      globe.rotation.y += vx || 0.0018; globe.rotation.x = THREE.MathUtils.clamp(globe.rotation.x + vy * (drag ? 1 : 0), -0.9, 0.9);
      if (!drag) { vx *= 0.95; vy *= 0.9; if (Math.abs(vx) < 0.0004) vx = 0; }
      cam.position.x += (px * 0.8 - cam.position.x) * 0.05; cam.position.y += (0.5 - py * 0.6 - cam.position.y) * 0.05; cam.lookAt(0, 0, 0);
      pulses.forEach(p => { p.t = (p.t + p.s) % 1; p.m.position.copy(p.curve.getPoint(p.t)); });
      ren.render(scene, cam);
    };
    loop();
    return () => {
      dead = true;
      cancelAnimationFrame(raf);
      ro.disconnect();
      el.removeEventListener('pointerdown', down);
      removeEventListener('pointerup', up);
      removeEventListener('pointermove', move);
      scene.traverse(obj => {
        const mesh = obj as THREE.Mesh;
        mesh.geometry?.dispose();
        if (Array.isArray(mesh.material)) mesh.material.forEach(m => m.dispose());
        else mesh.material?.dispose();
      });
      ren.dispose();
      el.innerHTML = '';
    };
  }, []);
  return <div ref={host} className={'globe-host ' + className} />;
}
