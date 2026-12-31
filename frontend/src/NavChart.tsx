import { useState, type PointerEvent } from "react";
import type { Nav } from "./api";
import { num } from "./ui";

const W = 800, H = 260, LEFT = 64, RIGHT = 16, TOP = 12, BOTTOM = 28;

/** Single-series NAV line. Numbers are converted to floats for plotting only. */
export default function NavChart({ history }: { history: Nav[] }) {
  const [hover, setHover] = useState<number | null>(null);
  if (history.length < 2) return <p className="empty">Not enough NAV history to plot.</p>;

  const values = history.map((h) => Number(h.nav_per_unit));
  const low = Math.min(...values), high = Math.max(...values);
  const pad = (high - low) * 0.1 || high * 0.01;
  const min = low - pad, max = high + pad;
  const x = (i: number) => LEFT + (i / (values.length - 1)) * (W - LEFT - RIGHT);
  const y = (v: number) => TOP + (1 - (v - min) / (max - min)) * (H - TOP - BOTTOM);
  const places = max - min < 0.5 ? 4 : 2;
  const ticks = [0, 1, 2, 3].map((i) => min + ((max - min) * i) / 3);

  function move(event: PointerEvent<SVGSVGElement>) {
    const box = event.currentTarget.getBoundingClientRect();
    const px = ((event.clientX - box.left) / box.width) * W;
    const i = Math.round(((px - LEFT) / (W - LEFT - RIGHT)) * (values.length - 1));
    setHover(Math.max(0, Math.min(values.length - 1, i)));
  }

  const point = hover === null ? null : history[hover];
  return (
    <figure className="chart">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="NAV per unit over time"
           onPointerMove={move} onPointerLeave={() => setHover(null)}>
        {ticks.map((t) => (
          <g key={t}>
            <line x1={LEFT} x2={W - RIGHT} y1={y(t)} y2={y(t)} className="grid" />
            <text x={LEFT - 8} y={y(t) + 4} textAnchor="end">{t.toFixed(places)}</text>
          </g>
        ))}
        {[0, Math.floor(values.length / 2), values.length - 1].map((i, n) => (
          <text key={i} x={x(i)} y={H - 6} textAnchor={(["start", "middle", "end"] as const)[n]}>{history[i].nav_date}</text>
        ))}
        <polyline className="series" points={values.map((v, i) => `${x(i)},${y(v)}`).join(" ")} />
        {hover !== null && (
          <g>
            <line x1={x(hover)} x2={x(hover)} y1={TOP} y2={H - BOTTOM} className="crosshair" />
            <circle cx={x(hover)} cy={y(values[hover])} r={5} className="marker" />
          </g>
        )}
      </svg>
      <figcaption aria-live="polite">
        {point ? `${point.nav_date}: NAV ${num(point.nav_per_unit, 6)}` : "Hover the chart for daily values."}
      </figcaption>
    </figure>
  );
}
