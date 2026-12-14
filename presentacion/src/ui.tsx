import type { CSSProperties, FC, ReactNode } from "react";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame } from "remotion";

/** Tema claro: papel, tinta y un único color de acento. Las gráficas añaden trama, no más colores. */
export const C = {
  page: "#f6f4ee",
  ink: "#17191c",
  soft: "#646a70",
  line: "#d3d0c6",
  accent: "#1d4ed8",
  tint: "#dbe5ff",
};

export const SANS = "'Segoe UI Variable Text', 'Segoe UI', system-ui, sans-serif";
export const DISPLAY = "'Segoe UI Variable Display', 'Segoe UI', system-ui, sans-serif";
export const MONO = "'Cascadia Mono', Consolas, monospace";

export const FPS = 30;
/** Cada diapositiva se anima durante estos fotogramas y luego se queda quieta. */
export const DURATION = 5 * FPS;

export const AUTHORS = "Iván Ruiz · Alejandro Paniagua";

export type SlideProps = { n: number; total: number };

const EASE = Easing.bezier(0.16, 1, 0.3, 1);
const CLAMP = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

/** Avance de 0 a 1 de una animación que empieza en `at` y dura `length` fotogramas. */
export const useProgress = (at: number, length = 20): number => {
  const frame = useCurrentFrame();
  return interpolate(frame, [at, at + length], [0, 1], { ...CLAMP, easing: EASE });
};

/** Número con coma decimal. */
export const num = (value: number, decimals = 1): string => value.toFixed(decimals).replace(".", ",");

/** Aparece con un fundido y una subida corta. */
export const In: FC<{ at: number; children: ReactNode; style?: CSSProperties }> = ({ at, children, style }) => {
  const progress = useProgress(at, 18);
  return <div style={{ opacity: progress, translate: `0px ${(1 - progress) * 18}px`, ...style }}>{children}</div>;
};

/** Línea fina de separación. */
export const Rule: FC<{ strong?: boolean; style?: CSSProperties }> = ({ strong, style }) => (
  <div style={{ height: strong ? 3 : 2, flexShrink: 0, backgroundColor: strong ? C.ink : C.line, ...style }} />
);

/** La página, sin marco. */
export const Page: FC<{ children: ReactNode; style?: CSSProperties }> = ({ children, style }) => (
  <AbsoluteFill
    style={{ backgroundColor: C.page, color: C.ink, fontFamily: SANS, padding: "64px 110px 48px", display: "flex", flexDirection: "column", boxSizing: "border-box", ...style }}
  >
    {children}
  </AbsoluteFill>
);

/** Marco común: sección, título que enuncia la conclusión y pie con el número. */
export const Frame: FC<SlideProps & { section: string; title: ReactNode; children?: ReactNode }> = ({ n, total, section, title, children }) => (
  <Page>
    <div style={{ fontFamily: MONO, fontSize: 24, letterSpacing: 3, textTransform: "uppercase", color: C.accent }}>{section}</div>
    <In at={2}>
      <div style={{ fontFamily: DISPLAY, fontSize: 74, fontWeight: 600, lineHeight: 1.08, marginTop: 14, letterSpacing: -1.5 }}>{title}</div>
    </In>
    <Rule strong style={{ marginTop: 26 }} />
    <div style={{ flex: 1, marginTop: 34, display: "flex", flexDirection: "column", minHeight: 0, position: "relative" }}>{children}</div>
    <div style={{ display: "flex", justifyContent: "flex-end", fontFamily: MONO, fontSize: 21, color: C.soft, letterSpacing: 1 }}>
      <div>
        {String(n).padStart(2, "0")} / {total}
      </div>
    </div>
  </Page>
);

/** Fila de tabla: concepto a la izquierda y valor a la derecha. */
export const Line: FC<{ at: number; label: ReactNode; value: ReactNode; size?: number; strong?: boolean; color?: string }> = ({
  at,
  label,
  value,
  size = 36,
  strong,
  color,
}) => (
  <In at={at}>
    <div
      style={{
        display: "flex",
        justifyContent: "space-between",
        alignItems: "baseline",
        gap: 30,
        fontSize: size,
        fontWeight: strong ? 700 : 400,
        padding: "9px 0",
        borderBottom: `2px solid ${C.line}`,
        color,
      }}
    >
      <div>{label}</div>
      <div style={{ whiteSpace: "nowrap", fontVariantNumeric: "tabular-nums", fontWeight: strong ? 700 : 600 }}>{value}</div>
    </div>
  </In>
);

/** Etiqueta breve que anota una gráfica o un bloque. */
export const Tag: FC<{ at: number; children: ReactNode; style?: CSSProperties }> = ({ at, children, style }) => {
  const progress = useProgress(at, 14);
  return (
    <div
      style={{
        display: "inline-block",
        backgroundColor: C.accent,
        color: "#fff",
        fontSize: 28,
        fontWeight: 600,
        padding: "8px 20px",
        borderRadius: 6,
        whiteSpace: "nowrap",
        opacity: progress,
        translate: `0px ${(1 - progress) * 12}px`,
        ...style,
      }}
    >
      {children}
    </div>
  );
};

/** Resalta una frase: un fondo de acento claro que entra de izquierda a derecha. */
export const Mark: FC<{ at: number; children: ReactNode }> = ({ at, children }) => {
  const progress = useProgress(at, 16);
  return (
    <span
      style={{
        backgroundImage: `linear-gradient(${C.tint}, ${C.tint})`,
        backgroundRepeat: "no-repeat",
        backgroundSize: `${progress * 100}% 100%`,
        padding: "0 8px",
        margin: "0 -8px",
        fontWeight: 600,
      }}
    >
      {children}
    </span>
  );
};

/** Cifra grande con su pie. Cuenta desde cero al aparecer. */
export const Big: FC<{ at: number; value: number; decimals?: number; prefix?: string; unit?: string; label: ReactNode; color?: string; size?: number }> = ({
  at,
  value,
  decimals = 0,
  prefix = "",
  unit = "",
  label,
  color = C.ink,
  size = 150,
}) => {
  const progress = useProgress(at, 30);
  return (
    <In at={at} style={{ flex: 1 }}>
      <div style={{ fontFamily: DISPLAY, fontSize: size, fontWeight: 600, lineHeight: 1, color, fontVariantNumeric: "tabular-nums", whiteSpace: "nowrap", letterSpacing: -3 }}>
        {prefix}
        {num(value * progress, decimals)}
        <span style={{ fontSize: size * 0.4, marginLeft: 10, letterSpacing: 0 }}>{unit}</span>
      </div>
      <div style={{ fontSize: 28, color: C.soft, marginTop: 10, lineHeight: 1.3 }}>{label}</div>
    </In>
  );
};

/** Lista de puntos que entran uno tras otro. */
export const Bullets: FC<{ at: number; items: ReactNode[]; size?: number; gap?: number }> = ({ at, items, size = 36, gap = 18 }) => (
  <div style={{ display: "flex", flexDirection: "column", gap }}>
    {items.map((item, i) => (
      <In key={i} at={at + i * 9}>
        <div style={{ display: "flex", gap: 22, fontSize: size, lineHeight: 1.35 }}>
          <div style={{ width: 14, height: 14, backgroundColor: C.accent, flexShrink: 0, marginTop: size * 0.5 }} />
          <div>{item}</div>
        </div>
      </In>
    ))}
  </div>
);

/**
 * Rellenos de las series. Se distinguen por trama además de por color, así se leen
 * también sin color: la nuestra en acento, y las demás en tinta, rayada y en hueco.
 */
export const FILLS: CSSProperties[] = [
  { backgroundColor: C.accent, border: `3px solid ${C.accent}` },
  { backgroundColor: C.ink, border: `3px solid ${C.ink}` },
  { backgroundImage: `repeating-linear-gradient(45deg, ${C.ink} 0 4px, transparent 4px 12px)`, border: `3px solid ${C.ink}` },
  { backgroundColor: C.page, border: `3px solid ${C.ink}` },
];

/** Leyenda de series. */
export const Legend: FC<{ names: string[]; at: number; fills?: number[] }> = ({ names, at, fills }) => (
  <In at={at}>
    <div style={{ display: "flex", gap: 44, fontSize: 27 }}>
      {names.map((name, i) => (
        <div key={name} style={{ display: "flex", alignItems: "center", gap: 12, whiteSpace: "nowrap" }}>
          <div style={{ width: 26, height: 26, boxSizing: "border-box", ...FILLS[fills ? fills[i] : i] }} />
          {name}
        </div>
      ))}
    </div>
  </In>
);

/** Barras verticales agrupadas, de 0 a 100. `values[g][s]`: serie `s` del grupo `g`. */
export const GroupedBars: FC<{ at: number; groups: string[]; values: number[][]; height?: number; barWidth?: number }> = ({
  at,
  groups,
  values,
  height = 430,
  barWidth = 84,
}) => {
  const frame = useCurrentFrame();
  return (
    <div style={{ display: "flex", gap: 36, alignItems: "flex-start", flex: 1 }}>
      {groups.map((group, g) => (
        <div key={group} style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center" }}>
          <div style={{ display: "flex", gap: 8, alignItems: "flex-end", height, borderBottom: `3px solid ${C.ink}`, width: "100%", justifyContent: "center" }}>
            {values[g].map((value, s) => {
              const start = at + g * 8 + s * 4;
              const grow = interpolate(frame, [start, start + 28], [0, 1], { ...CLAMP, easing: EASE });
              return (
                <div key={s} style={{ display: "flex", flexDirection: "column", alignItems: "center", width: barWidth }}>
                  <div
                    style={{
                      fontSize: 26,
                      fontWeight: 600,
                      marginBottom: 6,
                      whiteSpace: "nowrap",
                      fontVariantNumeric: "tabular-nums",
                      opacity: interpolate(frame, [start + 18, start + 30], [0, 1], CLAMP),
                    }}
                  >
                    {num(value)}
                  </div>
                  <div style={{ width: "100%", boxSizing: "border-box", height: (height - 46) * (value / 100) * grow, borderBottom: "none", ...FILLS[s] }} />
                </div>
              );
            })}
          </div>
          <div style={{ fontSize: 28, marginTop: 12, textAlign: "center", lineHeight: 1.2 }}>{group}</div>
        </div>
      ))}
    </div>
  );
};

/** Barras horizontales, una por fila, con el valor al final. */
export const Rows: FC<{ at: number; rows: { label: string; value: number; fill?: number; note?: string }[]; max: number; unit: string; decimals?: number; labelWidth?: number }> = ({
  at,
  rows,
  max,
  unit,
  decimals = 1,
  labelWidth = 360,
}) => {
  const frame = useCurrentFrame();
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 26 }}>
      {rows.map((row, i) => {
        const start = at + i * 10;
        const grow = interpolate(frame, [start, start + 30], [0, 1], { ...CLAMP, easing: EASE });
        return (
          <div key={row.label} style={{ display: "flex", alignItems: "center", gap: 24 }}>
            <div style={{ width: labelWidth, fontSize: 32, textAlign: "right", whiteSpace: "nowrap" }}>{row.label}</div>
            <div style={{ flex: 1, display: "flex", alignItems: "center", gap: 20 }}>
              <div style={{ width: `${(row.value / max) * 62 * grow}%`, height: 58, boxSizing: "border-box", flexShrink: 0, ...FILLS[row.fill ?? 1] }} />
              <div style={{ fontFamily: DISPLAY, fontSize: 48, fontWeight: 600, whiteSpace: "nowrap", fontVariantNumeric: "tabular-nums", opacity: grow }}>
                {num(row.value * grow, decimals)} {unit}
              </div>
              {row.note ? <div style={{ fontSize: 26, color: C.soft, opacity: grow, whiteSpace: "nowrap" }}>{row.note}</div> : null}
            </div>
          </div>
        );
      })}
    </div>
  );
};

/** Fragmento de código o de JSON. */
export const Code: FC<{ children: ReactNode; bad?: boolean }> = ({ children, bad }) => (
  <span style={{ fontFamily: MONO, fontSize: "0.9em", color: bad ? C.soft : C.ink, textDecoration: bad ? "line-through" : undefined, whiteSpace: "nowrap" }}>{children}</span>
);
