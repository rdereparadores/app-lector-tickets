import type { CSSProperties, FC, ReactNode } from "react";
import { interpolate, useCurrentFrame } from "remotion";
import { C, DISPLAY, FILLS, In, MONO, num, useProgress } from "./ui";

const CLAMP = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

/** Dibujo esquemático de un ticket: cabecera, líneas de producto y total. */
export const MiniTicket: FC<{ width?: number; rows?: number; style?: CSSProperties }> = ({ width = 150, rows = 7, style }) => {
  const u = width / 150;
  const widths = [70, 52, 84, 60, 76, 48, 66, 58];
  return (
    <div
      style={{
        width,
        boxSizing: "border-box",
        backgroundColor: "#fff",
        border: `3px solid ${C.ink}`,
        padding: `${14 * u}px ${12 * u}px`,
        display: "flex",
        flexDirection: "column",
        gap: 9 * u,
        flexShrink: 0,
        ...style,
      }}
    >
      <div style={{ height: 9 * u, width: "60%", alignSelf: "center", backgroundColor: C.ink }} />
      <div style={{ height: 4 * u, width: "40%", alignSelf: "center", backgroundColor: C.line, marginBottom: 4 * u }} />
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} style={{ display: "flex", justifyContent: "space-between" }}>
          <div style={{ height: 5 * u, width: `${widths[i % widths.length]}%`, backgroundColor: C.soft }} />
          <div style={{ height: 5 * u, width: "16%", backgroundColor: C.soft }} />
        </div>
      ))}
      <div style={{ borderTop: `3px solid ${C.ink}`, paddingTop: 8 * u, display: "flex", justifyContent: "space-between" }}>
        <div style={{ height: 8 * u, width: "30%", backgroundColor: C.ink }} />
        <div style={{ height: 8 * u, width: "26%", backgroundColor: C.accent }} />
      </div>
    </div>
  );
};

/** Caja de un diagrama de flujo. */
export const Box: FC<{ at: number; title: ReactNode; sub?: ReactNode; accent?: boolean; style?: CSSProperties; children?: ReactNode }> = ({
  at,
  title,
  sub,
  accent,
  style,
  children,
}) => (
  <In at={at} style={{ flex: 1, display: "flex", ...style }}>
    <div
      style={{
        flex: 1,
        boxSizing: "border-box",
        border: `3px solid ${accent ? C.accent : C.ink}`,
        backgroundColor: accent ? C.accent : "#fff",
        color: accent ? "#fff" : C.ink,
        padding: "22px 26px",
        display: "flex",
        flexDirection: "column",
        justifyContent: "center",
      }}
    >
      {children}
      <div style={{ fontFamily: DISPLAY, fontSize: 36, fontWeight: 600, lineHeight: 1.15 }}>{title}</div>
      {sub ? <div style={{ fontSize: 25, marginTop: 6, lineHeight: 1.3, color: accent ? "#ffffffd9" : C.soft }}>{sub}</div> : null}
    </div>
  </In>
);

/** Flecha horizontal que se dibuja de izquierda a derecha. La etiqueta va encima, centrada. */
export const Arrow: FC<{ at: number; length?: number; label?: string }> = ({ at, length = 90, label }) => {
  const progress = useProgress(at, 14);
  const text: CSSProperties = { fontFamily: MONO, fontSize: 20, lineHeight: "26px", height: 26, whiteSpace: "nowrap", padding: "0 14px" };
  return (
    <div style={{ minWidth: length, flexShrink: 0, alignSelf: "center", display: "flex", flexDirection: "column", alignItems: "stretch", gap: 6 }}>
      {label ? <div style={{ ...text, textAlign: "center", color: C.soft, opacity: progress }}>{label}</div> : null}
      <div style={{ display: "flex", alignItems: "center", scale: `${progress} 1`, transformOrigin: "left center", padding: "0 8px" }}>
        <div style={{ flex: 1, height: 4, backgroundColor: C.ink }} />
        <div style={{ width: 0, height: 0, borderTop: "11px solid transparent", borderBottom: "11px solid transparent", borderLeft: `16px solid ${C.ink}` }} />
      </div>
      {label ? <div style={text} /> : null}
    </div>
  );
};

/** Una casilla por elemento: las primeras `marked` van en el color de acento. */
export const Waffle: FC<{ at: number; total: number; marked: number; rows: number; size?: number; gap?: number }> = ({ at, total, marked, rows, size = 22, gap = 6 }) => {
  const frame = useCurrentFrame();
  const shown = interpolate(frame, [at, at + 45], [0, total], CLAMP);
  return (
    <div style={{ display: "grid", gridTemplateRows: `repeat(${rows}, ${size}px)`, gridAutoFlow: "column", gridAutoColumns: `${size}px`, gap }}>
      {Array.from({ length: total }, (_, i) => (
        <div key={i} style={{ backgroundColor: i < marked ? C.accent : "#b8b4a7", opacity: i < shown ? 1 : 0 }} />
      ))}
    </div>
  );
};

/** Barra partida en proporción a los valores, con una etiqueta por tramo. */
export const Share: FC<{ at: number; parts: { value: number; fill: number; label: string; top?: boolean }[]; height?: number }> = ({ at, parts, height = 64 }) => {
  const progress = useProgress(at, 30);
  return (
    <div style={{ padding: "46px 0", width: `${progress * 100}%`, overflow: "visible" }}>
      <div style={{ display: "flex", gap: 4, height }}>
        {parts.map((part) => (
          <div key={part.label} style={{ flex: part.value, position: "relative", boxSizing: "border-box", minWidth: 0, ...FILLS[part.fill] }}>
            <div style={{ position: "absolute", left: -3, [part.top ? "bottom" : "top"]: height + 6, fontSize: 27, whiteSpace: "nowrap", opacity: progress > 0.95 ? 1 : 0 }}>{part.label}</div>
          </div>
        ))}
      </div>
    </div>
  );
};

type Point = { label: string; value: number; invalid: number; chosen?: boolean };

/** Gráfica pequeña de un hiperparámetro: F1 de campos por valor, con el elegido resaltado. */
export const DotPlot: FC<{ at: number; name: string; points: Point[]; min?: number; max?: number }> = ({ at, name, points, min = 94, max = 98 }) => {
  const frame = useCurrentFrame();
  const y = (value: number) => 150 - ((value - min) / (max - min)) * 110;
  const x = (i: number) => 190 + i * 230;
  const draw = interpolate(frame, [at + 6, at + 30], [0, 1], CLAMP);
  return (
    <div style={{ flex: 1 }}>
      <In at={at}>
        <div style={{ fontFamily: DISPLAY, fontSize: 36, fontWeight: 600 }}>{name}</div>
      </In>
      <svg viewBox="0 0 800 240" style={{ width: "100%", display: "block" }}>
        {[94, 96, 98].map((tick) => (
          <g key={tick}>
            <line x1={90} x2={760} y1={y(tick)} y2={y(tick)} stroke={C.line} strokeWidth={2} />
            <text x={74} y={y(tick) + 8} textAnchor="end" fontSize={22} fill={C.soft}>
              {tick}
            </text>
          </g>
        ))}
        <polyline
          points={points.map((point, i) => `${x(i)},${y(point.value)}`).join(" ")}
          fill="none"
          stroke={C.ink}
          strokeWidth={4}
          pathLength={1}
          strokeDasharray={1}
          strokeDashoffset={1 - draw}
        />
        {points.map((point, i) => {
          const pop = interpolate(frame, [at + 8 + i * 6, at + 18 + i * 6], [0, 1], CLAMP);
          return (
            <g key={point.label} opacity={pop}>
              <circle cx={x(i)} cy={y(point.value)} r={point.chosen ? 18 : 13} fill={point.chosen ? C.accent : C.page} stroke={point.chosen ? C.accent : C.ink} strokeWidth={4} />
              <text x={x(i)} y={y(point.value) - 28} textAnchor="middle" fontSize={30} fontWeight={600} fill={C.ink}>
                {num(point.value)}
              </text>
              <text x={x(i)} y={198} textAnchor="middle" fontSize={30} fontWeight={point.chosen ? 700 : 400} fill={C.ink}>
                {point.label}
              </text>
              <text x={x(i)} y={230} textAnchor="middle" fontSize={22} fill={C.soft}>
                {point.invalid} inválidas
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
};

/** Tarjeta con un fragmento de JSON. Las líneas marcadas se tachan o se resaltan. */
export const JsonCard: FC<{ at: number; title: string; lines: { text: string; bad?: boolean; good?: boolean }[]; size?: number; style?: CSSProperties }> = ({ at, title, lines, size = 29, style }) => (
  <In at={at} style={style}>
    <div style={{ backgroundColor: "#fff", border: `3px solid ${C.ink}` }}>
      <div style={{ fontFamily: MONO, fontSize: 21, letterSpacing: 2, textTransform: "uppercase", color: C.soft, padding: "10px 20px", borderBottom: `2px solid ${C.line}` }}>{title}</div>
      <div style={{ padding: "12px 0", fontFamily: MONO, fontSize: size, lineHeight: 1.55 }}>
        {lines.map((line) => (
          <div
            key={line.text}
            style={{
              padding: "0 20px",
              whiteSpace: "nowrap",
              backgroundColor: line.good ? C.tint : undefined,
              fontWeight: line.good ? 700 : 400,
              color: line.bad ? C.soft : C.ink,
              textDecoration: line.bad ? "line-through" : undefined,
            }}
          >
            {line.text}
          </div>
        ))}
      </div>
    </div>
  </In>
);

/** Dato suelto: cifra grande y una línea que la explica. */
export const Tile: FC<{ at: number; value: ReactNode; label: ReactNode; accent?: boolean; size?: number }> = ({ at, value, label, accent, size = 124 }) => (
  <In at={at} style={{ flex: 1 }}>
    <div style={{ borderTop: `6px solid ${accent ? C.accent : C.ink}`, paddingTop: 18 }}>
      <div style={{ fontFamily: DISPLAY, fontSize: size, fontWeight: 600, lineHeight: 1, letterSpacing: -3, whiteSpace: "nowrap", color: accent ? C.accent : C.ink }}>{value}</div>
      <div style={{ fontSize: 29, color: C.soft, marginTop: 22, lineHeight: 1.3 }}>{label}</div>
    </div>
  </In>
);
