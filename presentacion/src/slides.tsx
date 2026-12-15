import type { CSSProperties, FC, ReactNode } from "react";
import { Img, interpolate, staticFile, useCurrentFrame } from "remotion";
import { AUTHORS, C, DISPLAY, FILLS, Frame, GroupedBars, In, Legend, MONO, Mark, Page, Rows, Rule, type SlideProps, num } from "./ui";
import { Arrow, Box, DotPlot, JsonCard, MiniTicket, Share, Tile, Waffle } from "./visuals";

/** La frase que resume la diapositiva. Una sola. */
const Takeaway: FC<{ at: number; children: ReactNode }> = ({ at, children }) => (
  <In at={at}>
    <div style={{ fontSize: 38, lineHeight: 1.3, borderLeft: `8px solid ${C.accent}`, paddingLeft: 26 }}>{children}</div>
  </In>
);

/** Pie centrado bajo un dibujo. No ocupa sitio: así no desplaza el eje de las flechas. */
const Under: FC<{ children: ReactNode }> = ({ children }) => (
  <div style={{ position: "absolute", top: "100%", left: "50%", translate: "-50% 0", marginTop: 12, fontSize: 25, color: C.soft, whiteSpace: "nowrap" }}>{children}</div>
);

const Fill = () => <div style={{ flex: 1 }} />;

const TICKET_JSON = [{ text: '"merchant": "CAFETERIA…"' }, { text: '"date": "2026-12-03"' }, { text: '"items": [ … ]' }, { text: '"total": 16.60' }];

const Title: FC<SlideProps> = () => (
  <Page style={{ padding: "90px 110px 70px" }}>
    <In at={0}>
      <div style={{ fontFamily: MONO, fontSize: 26, letterSpacing: 3, textTransform: "uppercase", color: C.accent }}>Aprendizaje Automático y Aprendizaje Profundo · 2026</div>
    </In>
    <div style={{ flex: 1, display: "flex", alignItems: "center", gap: 70 }}>
      <In at={8} style={{ flex: 1 }}>
        <div style={{ fontFamily: DISPLAY, fontSize: 176, fontWeight: 600, lineHeight: 0.95, letterSpacing: -6 }}>
          Lector
          <br />
          de tickets
        </div>
      </In>
      <div style={{ display: "flex", alignItems: "center" }}>
        <In at={20}>
          <MiniTicket width={230} rows={8} />
        </In>
        <Arrow at={30} length={130} />
        <JsonCard at={38} title="JSON" lines={TICKET_JSON} size={27} />
      </div>
    </div>
    <In at={24}>
      <div style={{ fontSize: 44, lineHeight: 1.25 }}>
        Un modelo de visión y lenguaje afinado para leer tickets <Mark at={44}>dentro del móvil</Mark>
      </div>
    </In>
    <Rule strong style={{ marginTop: 40 }} />
    <In at={34}>
      <div style={{ fontSize: 34, marginTop: 24, fontWeight: 600 }}>{AUTHORS}</div>
    </In>
  </Page>
);

const CHORES = ["Leer el ticket línea a línea", "Sumar lo de cada uno", "Teclear los importes"];

const Motivation: FC<SlideProps> = (p) => (
  <Frame {...p} section="Motivación" title="Cada café acaba en hacer cuentas a mano">
    <Fill />
    <div style={{ display: "flex", alignItems: "center" }}>
      <In at={8} style={{ position: "relative" }}>
        <MiniTicket width={190} rows={6} />
        <Under>el café de cada día</Under>
      </In>
      <Arrow at={18} length={150} label="a mano" />
      <div style={{ flex: 1, display: "flex", flexDirection: "column", gap: 14 }}>
        {CHORES.map((chore, i) => (
          <In key={chore} at={26 + i * 10}>
            <div style={{ display: "flex", alignItems: "center", gap: 24, border: `3px solid ${C.ink}`, backgroundColor: "#fff", padding: "20px 28px" }}>
              <div style={{ fontFamily: MONO, fontSize: 26, color: C.accent }}>{String(i + 1).padStart(2, "0")}</div>
              <div style={{ fontFamily: DISPLAY, fontSize: 38, fontWeight: 600 }}>{chore}</div>
            </div>
          </In>
        ))}
      </div>
      <Arrow at={58} length={150} />
      <Box at={64} accent title="Tricount" sub="gastos del grupo" style={{ flex: "0 0 300px", alignSelf: "center" }} />
    </div>
    <Fill />
    <Takeaway at={78}>
      Cafetería de Derecho, a diario: <Mark at={88}>las mismas cuentas cada vez</Mark>.
    </Takeaway>
    <div style={{ height: 34 }} />
  </Frame>
);

const Problem: FC<SlideProps> = (p) => (
  <Frame {...p} section="Planteamiento" title="De la foto al JSON, sin que la foto salga del móvil">
    <Fill />
    <div style={{ display: "flex", alignItems: "center", gap: 30 }}>
      <In at={8} style={{ flex: 1 }}>
        <div style={{ border: `4px dashed ${C.ink}`, borderRadius: 34, padding: "50px 40px 26px", position: "relative" }}>
          <div style={{ position: "absolute", top: -20, left: 40, backgroundColor: C.page, padding: "0 16px", fontFamily: MONO, fontSize: 24, letterSpacing: 2, textTransform: "uppercase" }}>En el teléfono</div>
          <div style={{ display: "flex", alignItems: "center" }}>
            <div>
              <MiniTicket width={230} rows={8} />
            </div>
            <Arrow at={18} length={110} />
            <Box at={24} accent title="Modelo afinado" sub="850 M" />
            <Arrow at={34} length={110} />
            <JsonCard at={40} title="JSON" lines={TICKET_JSON} size={29} />
          </div>
        </div>
      </In>
      <In at={54}>
        <div style={{ width: 250, textAlign: "center", color: C.soft }}>
          <div style={{ border: `3px solid ${C.soft}`, padding: "26px 10px", fontFamily: DISPLAY, fontSize: 36, fontWeight: 600, textDecoration: "line-through" }}>Servidor</div>
          <div style={{ fontSize: 27, marginTop: 12 }}>no interviene</div>
        </div>
      </In>
    </div>
    <Fill />
    <div style={{ display: "flex", gap: 18, marginBottom: 34 }}>
      {["Dataset", "Aumento de datos", "Fine-tune", "Hiperparámetros", "Inferencia"].map((step, i) => (
        <In key={step} at={64 + i * 5} style={{ flex: 1 }}>
          <div style={{ borderTop: `6px solid ${C.ink}`, paddingTop: 12 }}>
            <div style={{ fontFamily: MONO, fontSize: 24, color: C.accent }}>0{i + 1}</div>
            <div style={{ fontSize: 32, fontWeight: 600 }}>{step}</div>
          </div>
        </In>
      ))}
    </div>
  </Frame>
);

const DataSources: FC<SlideProps> = (p) => (
  <Frame {...p} section="1 · Dataset" title="630 imágenes: 38 reales y 592 sintéticas">
    <Fill />
    <div style={{ display: "flex", gap: 80, alignItems: "center", marginBottom: 70 }}>
      <div style={{ position: "relative" }}>
        <Waffle at={10} total={630} marked={38} rows={18} />
        <In at={50} style={{ position: "absolute", top: "100%", left: 0 }}>
          <div style={{ display: "flex", gap: 40, fontSize: 30, marginTop: 22, whiteSpace: "nowrap" }}>
            <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
              <div style={{ width: 26, height: 26, backgroundColor: C.accent }} />
              <b>38</b> reales
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
              <div style={{ width: 26, height: 26, backgroundColor: "#b8b4a7" }} />
              <b>592</b> sintéticas
            </div>
          </div>
        </In>
      </div>
      <div style={{ flex: 1 }}>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "center" }}>
          <In at={46} style={{ position: "relative" }}>
            <MiniTicket width={150} style={{ borderColor: C.accent }} />
            <Under>1 real</Under>
          </In>
          <Arrow at={56} length={120} label="generador" />
          <In at={64} style={{ position: "relative" }}>
            <div style={{ position: "relative", width: 286, height: 218 }}>
              {[0, 1, 2].map((i) => (
                <MiniTicket key={i} width={150} style={{ position: "absolute", left: i * 68, top: i * 16, backgroundColor: ["#fff", "#efe9da", "#e4e8ef"][i] }} />
              ))}
            </div>
            <Under>variantes</Under>
          </In>
        </div>
      </div>
    </div>
    <Fill />
  </Frame>
);

const DataLabels: FC<SlideProps> = (p) => (
  <Frame {...p} section="1 · Dataset" title="Etiquetar con un profesor, partir por grupos">
    <Fill />
    <div style={{ display: "flex", alignItems: "stretch" }}>
      <In at={8} style={{ alignSelf: "center" }}>
        <MiniTicket width={120} rows={5} />
      </In>
      <Arrow at={14} />
      <Box at={18} title="Modelo profesor" sub="Claude Opus + guía" />
      <Arrow at={26} />
      <Box at={30} title="Validación" sub="esquema y aritmética" />
      <Arrow at={38} />
      <Box at={42} title="Revisión humana" sub="el test, campo a campo" />
      <Arrow at={50} />
      <JsonCard at={54} title="Etiqueta" lines={[{ text: '"total": 16.60' }, { text: '"tip": null', good: true }]} size={25} style={{ alignSelf: "center" }} />
    </div>
    <Fill />
    <Share
      at={66}
      parts={[
        { value: 476, fill: 1, label: "train · 476" },
        { value: 51, fill: 2, label: "val · 51" },
        { value: 10, fill: 0, label: "test · 10 reales", top: true },
        { value: 93, fill: 3, label: "test_synth · 93" },
      ]}
    />
    <div style={{ height: 30 }} />
    <Takeaway at={96}>
      Un ticket y sus variantes comparten plantilla: <Mark at={106}>van a la misma partición</Mark>.
    </Takeaway>
    <div style={{ height: 30 }} />
  </Frame>
);

const REVIEW_NOTES = [
  { title: "Aviso automático", text: "los productos no suman el total", accent: true },
  { title: "Foto", text: "el ticket, a la izquierda" },
  { title: "Etiqueta", text: "cada campo se corrige a mano" },
];

const LabelStudio: FC<SlideProps> = (p) => (
  <Frame {...p} section="1 · Dataset" title="Revisión humana en Label Studio">
    <div style={{ flex: 1, display: "flex", gap: 70, alignItems: "center", minHeight: 0 }}>
      <In at={8}>
        <div style={{ position: "relative", border: `3px solid ${C.ink}`, backgroundColor: "#fff" }}>
          <Img src={staticFile("label-studio.png")} style={{ height: 690, display: "block" }} />
          <In at={36} style={{ position: "absolute", left: "49.5%", top: "0.4%", width: "28.5%", height: "4.2%" }}>
            <div style={{ width: "100%", height: "100%", border: `5px solid ${C.accent}`, boxSizing: "border-box" }} />
          </In>
        </div>
      </In>
      <div style={{ flex: 1, display: "flex", flexDirection: "column", gap: 44 }}>
        {REVIEW_NOTES.map((note, i) => (
          <In key={note.title} at={36 + i * 14}>
            <div style={{ borderLeft: `8px solid ${note.accent ? C.accent : C.ink}`, paddingLeft: 26 }}>
              <div style={{ fontFamily: DISPLAY, fontSize: 44, fontWeight: 600, lineHeight: 1.15 }}>{note.title}</div>
              <div style={{ fontSize: 30, color: C.soft, marginTop: 6 }}>{note.text}</div>
            </div>
          </In>
        ))}
      </div>
    </div>
  </Frame>
);

const AUGMENTS: { name: string; style?: CSSProperties; no?: boolean }[] = [
  { name: "Original" },
  { name: "Giro", style: { rotate: "4deg" } },
  { name: "Perspectiva", style: { transform: "perspective(500px) rotateY(28deg)" } },
  { name: "Luz y sombra", style: { backgroundImage: "linear-gradient(115deg, #fff 25%, #8d897e)" } },
  { name: "Desenfoque", style: { filter: "blur(2.5px)" } },
  { name: "Compresión", style: { filter: "contrast(1.5) saturate(0.4)", backgroundColor: "#efece2" } },
];

const Augment: FC<SlideProps> = (p) => (
  <Frame {...p} section="2 · Aumento de datos" title="Aumento: otra foto del mismo ticket">
    <div style={{ display: "flex", justifyContent: "space-between" }}>
      {AUGMENTS.map((item, i) => (
        <In key={item.name} at={10 + i * 7}>
          <div style={{ width: 200, height: 250, display: "flex", alignItems: "center", justifyContent: "center", position: "relative" }}>
            <MiniTicket width={170} style={item.style} />
            {item.no ? <div style={{ position: "absolute", fontFamily: DISPLAY, fontSize: 170, fontWeight: 600, color: C.ink, lineHeight: 1 }}>×</div> : null}
          </div>
          <div style={{ fontSize: 26, textAlign: "center", marginTop: 8, color: item.no ? C.soft : C.ink, textDecoration: item.no ? "line-through" : undefined }}>{item.name}</div>
          {item.no ? <div style={{ fontSize: 23, textAlign: "center", color: C.soft }}>falsea la etiqueta</div> : null}
        </In>
      ))}
    </div>
    <Rule style={{ margin: "26px 0 26px" }} />
    <div style={{ display: "flex", gap: 70, alignItems: "center" }}>
      <div style={{ flex: 1.25 }}>
        <Rows
          at={60}
          max={812}
          unit=""
          decimals={0}
          labelWidth={330}
          rows={[
            { label: "train", value: 476, fill: 1 },
            { label: "+ aumento", value: 812, fill: 0 },
            { label: "+ CORD v2", value: 727, fill: 2 },
            { label: "+ dibujados", value: 120, fill: 3 },
          ]}
        />
      </div>
      <In at={90} style={{ flex: 0.75 }}>
        <div style={{ fontFamily: DISPLAY, fontSize: 104, fontWeight: 600, lineHeight: 1, letterSpacing: -2, whiteSpace: "nowrap" }}>97,1 → 97,2</div>
        <div style={{ fontSize: 29, color: C.soft, marginTop: 12, lineHeight: 1.3 }}>
          F1 de campos: <b style={{ color: C.ink }}>sin mejora medible</b>
        </div>
      </In>
    </div>
  </Frame>
);

const Model: FC<SlideProps> = (p) => (
  <Frame {...p} section="3 · Modelo base" title="VisionPsy2-850M: pequeño para caber en un móvil">
    <div style={{ display: "flex", gap: 80, flex: 1, alignItems: "center" }}>
      <div style={{ flex: 1.35 }}>
        <In at={10}>
          <div style={{ fontSize: 28, color: C.soft, marginBottom: 24 }}>RAM pico en el móvil</div>
        </In>
        <Rows
          at={16}
          max={5}
          unit="GB"
          labelWidth={300}
          rows={[
            { label: "VisionPsy2-850M", value: 1.2, fill: 0 },
            { label: "Qwen3.5-2B", value: 2.7, fill: 1 },
            { label: "Gemma 4 E2B", value: 4.8, fill: 2 },
          ]}
        />
      </div>
      <div style={{ flex: 0.65, display: "flex", flexDirection: "column", gap: 50 }}>
        <Tile at={40} value="850 M" label="parámetros" />
        <Tile at={52} accent value="× 2" label="más rápido que Qwen3.5-2B" />
      </div>
    </div>
  </Frame>
);

const FAILS = [
  { field: "Fecha", fail: "no la reordena", printed: "03/12/2026", got: '"0312-02-26"', want: '"2026-12-03"' },
  { field: "Descuento", fail: "no sabe decir null", printed: null, got: "0.0", want: "null" },
  { field: "Forma de pago", fail: "rellena lo que falta", printed: null, got: '"cash"', want: "null" },
];

const Grammar: FC<SlideProps> = (p) => {
  const columns = "1.25fr 1fr 1fr 1fr";
  const head: CSSProperties = { fontFamily: MONO, fontSize: 24, letterSpacing: 2, textTransform: "uppercase", color: C.soft };
  const cell: CSSProperties = { fontFamily: MONO, fontSize: 36, fontWeight: 600 };
  return (
    <Frame {...p} section="3 · Antes de afinar" title="Sin afinar lee bien, pero no conoce el formato">
      <Fill />
      <In at={8}>
        <div style={{ display: "grid", gridTemplateColumns: columns, columnGap: 40, paddingBottom: 16, borderBottom: `3px solid ${C.ink}` }}>
          <div />
          <div style={head}>En el ticket</div>
          <div style={head}>Sin afinar</div>
          <div style={{ ...head, color: C.accent }}>Etiqueta</div>
        </div>
      </In>
      {FAILS.map((row, i) => (
        <In key={row.field} at={18 + i * 14}>
          <div style={{ display: "grid", gridTemplateColumns: columns, columnGap: 40, alignItems: "center", padding: "30px 0", borderBottom: `2px solid ${C.line}` }}>
            <div>
              <div style={{ fontFamily: DISPLAY, fontSize: 40, fontWeight: 600, lineHeight: 1.15 }}>{row.field}</div>
              <div style={{ fontSize: 27, color: C.soft }}>{row.fail}</div>
            </div>
            {row.printed ? <div style={cell}>{row.printed}</div> : <div style={{ fontSize: 30, color: C.soft }}>no aparece</div>}
            <div style={{ ...cell, color: C.soft, textDecoration: "line-through" }}>{row.got}</div>
            <div>
              <span style={{ ...cell, backgroundColor: C.tint, padding: "4px 12px" }}>{row.want}</span>
            </div>
          </div>
        </In>
      ))}
      <Fill />
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 40 }}>
        <Takeaway at={66}>
          Fallos de <Mark at={76}>convención, no de lectura</Mark>.
        </Takeaway>
      </div>
    </Frame>
  );
};

const STACK = [
  ["PyTorch", "tensores y GPU"],
  ["Transformers", "modelos"],
  ["PEFT", "LoRA"],
  ["TRL", "entrenador"],
] as const;

const Kicker: FC<{ at: number; children: ReactNode }> = ({ at, children }) => (
  <In at={at}>
    <div style={{ fontFamily: MONO, fontSize: 24, letterSpacing: 2, textTransform: "uppercase", color: C.soft, marginBottom: 14 }}>{children}</div>
  </In>
);

const UnslothIntro: FC<SlideProps> = (p) => (
  <Frame {...p} section="4 · Fine-tune" title="Unsloth: afinar un modelo en una sola GPU">
    <Fill />
    <Kicker at={8}>Qué es</Kicker>
    <In at={12}>
      <div style={{ backgroundColor: C.accent, color: "#fff", padding: "20px 34px", display: "flex", alignItems: "center", justifyContent: "space-between" }}>
        <Img src={staticFile("unsloth-logo.png")} style={{ height: 96, display: "block" }} />
        <div style={{ fontSize: 30 }}>biblioteca de código abierto</div>
      </div>
    </In>
    <div style={{ display: "flex", gap: 10, marginTop: 10 }}>
      {STACK.map(([name, role], i) => (
        <In key={name} at={22 + i * 6} style={{ flex: 1 }}>
          <div style={{ border: `3px solid ${C.ink}`, backgroundColor: "#fff", padding: "20px 28px" }}>
            <div style={{ fontFamily: DISPLAY, fontSize: 38, fontWeight: 600 }}>{name}</div>
            <div style={{ fontSize: 26, color: C.soft }}>{role}</div>
          </div>
        </In>
      ))}
    </div>
    <Fill />
    <Kicker at={52}>Lo usamos para</Kicker>
    <div style={{ display: "flex", alignItems: "stretch", marginBottom: 34 }}>
      <Box at={56} title="Cargar" sub="from_pretrained" />
      <Arrow at={62} />
      <Box at={66} title="Añadir LoRA" sub="get_peft_model" />
      <Arrow at={72} />
      <Box at={76} title="Entrenar" sub="SFTTrainer" />
      <Arrow at={82} />
      <Box at={86} accent title="Fusionar" sub="save_pretrained_merged" />
    </div>
  </Frame>
);

const Unsloth: FC<SlideProps> = (p) => (
  <Frame {...p} section="4 · Fine-tune" title="LoRA con Unsloth: se entrena el 1,5 % de los pesos">
    <div style={{ display: "flex", alignItems: "center" }}>
      <In at={8}>
        <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 14 }}>
          <MiniTicket width={130} rows={5} />
          <div style={{ fontSize: 26, fontWeight: 600 }}>+</div>
          <div style={{ border: `3px solid ${C.ink}`, backgroundColor: "#fff", padding: "8px 18px", fontSize: 26 }}>instrucción</div>
        </div>
      </In>
      <Arrow at={18} length={100} />
      <In at={24} style={{ flex: 1 }}>
        <div style={{ display: "flex", alignItems: "stretch", gap: 10, height: 290 }}>
          <div
            style={{
              flex: 1,
              border: `3px solid ${C.ink}`,
              backgroundImage: `repeating-linear-gradient(45deg, ${C.line} 0 3px, transparent 3px 14px)`,
              display: "flex",
              flexDirection: "column",
              justifyContent: "center",
              alignItems: "center",
            }}
          >
            <div style={{ backgroundColor: C.page, padding: "10px 24px", textAlign: "center" }}>
              <div style={{ fontFamily: DISPLAY, fontSize: 40, fontWeight: 600 }}>Modelo base</div>
              <div style={{ fontSize: 27, color: C.soft }}>866 M · congelado</div>
            </div>
          </div>
          <div style={{ width: 150, backgroundColor: C.accent, color: "#fff", display: "flex", flexDirection: "column", justifyContent: "center", alignItems: "center", textAlign: "center" }}>
            <div style={{ fontFamily: DISPLAY, fontSize: 40, fontWeight: 600 }}>LoRA</div>
            <div style={{ fontSize: 25 }}>13,2 M</div>
            <div style={{ fontSize: 25 }}>se entrena</div>
          </div>
        </div>
      </In>
      <Arrow at={38} length={100} />
      <div style={{ position: "relative" }}>
        <JsonCard at={44} title="Respuesta" lines={TICKET_JSON} size={25} />
        <In at={52}>
          <Under>la pérdida solo cuenta aquí</Under>
        </In>
      </div>
    </div>
    <Fill />
    <div style={{ display: "flex", gap: 60, marginBottom: 36 }}>
      <Tile at={60} accent value="1,5 %" label="de los pesos" />
      <Tile at={70} value="6 min" label="RTX 4080 SUPER" />
      <Tile at={80} value="9,5 GB" label="de VRAM, sin QLoRA" />
    </div>
  </Frame>
);

const Hyper: FC<SlideProps> = (p) => (
  <Frame {...p} section="5 · Hiperparámetros" title="Barrido de hiperparámetros: uno cada vez">
    <div style={{ display: "flex", gap: 60 }}>
      <DotPlot at={8} name="Rango de LoRA" points={[{ label: "8", value: 95.4, invalid: 7 }, { label: "16", value: 96.4, invalid: 2, chosen: true }, { label: "32", value: 96.9, invalid: 1 }]} />
      <DotPlot at={20} name="Tasa de aprendizaje" points={[{ label: "1e-4", value: 95.2, invalid: 6 }, { label: "2e-4", value: 96.4, invalid: 2 }, { label: "5e-4", value: 97.1, invalid: 0, chosen: true }]} />
    </div>
    <div style={{ display: "flex", gap: 60, marginTop: 12 }}>
      <DotPlot at={32} name="Épocas" points={[{ label: "1", value: 94.5, invalid: 3 }, { label: "3", value: 96.4, invalid: 2, chosen: true }, { label: "5", value: 97.1, invalid: 2 }]} />
      <DotPlot at={44} name="Resolución" points={[{ label: "768 px", value: 94.2, invalid: 4 }, { label: "1024 px", value: 96.4, invalid: 2, chosen: true }, { label: "1280 px", value: 96.5, invalid: 3 }]} />
    </div>
    <Fill />
    <In at={76}>
      <div style={{ display: "flex", justifyContent: "space-between", fontSize: 28, marginBottom: 30 }}>
        <div style={{ color: C.soft }}>F1 de campos · en azul, lo elegido</div>
        <div>
          Mismo entrenamiento dos veces: 95,7 y 96,5. <Mark at={90}>Un punto es ruido.</Mark>
        </div>
      </div>
    </In>
  </Frame>
);

const Ablations: FC<SlideProps> = (p) => (
  <Frame {...p} section="5 · Qué aporta cada parte" title="Lo único imprescindible: los datos sintéticos">
    <Legend names={["F1 de campos", "F1 de líneas"]} at={10} />
    <div style={{ marginTop: 16, display: "flex" }}>
      <GroupedBars
        at={16}
        height={470}
        barWidth={88}
        groups={["Base", "Solo reales", "Sin visión", "+ aumento", "+ CORD", "+ dibujados"]}
        values={[
          [97.1, 94.9],
          [90.0, 82.6],
          [97.4, 95.1],
          [97.2, 94.2],
          [96.6, 94.7],
          [96.9, 95.6],
        ]}
      />
    </div>
    <Fill />
    <Takeaway at={76}>
      Sin sintéticos, <Mark at={86}>−7 en campos y −12 en líneas</Mark>. Lo demás es ruido.
    </Takeaway>
    <div style={{ height: 34 }} />
  </Frame>
);

const Test: FC<SlideProps> = (p) => (
  <Frame {...p} section="6 · Resultado" title="Test real: gana en campos, pierde en líneas">
    <Legend names={["Afinado, 4 bits", "VisionPsy2 sin afinar", "Qwen3.5-2B sin afinar", "OCR + reglas"]} at={10} />
    <div style={{ marginTop: 16, display: "flex" }}>
      <GroupedBars
        at={18}
        height={600}
        barWidth={100}
        groups={["F1 de campos", "F1 de líneas", "Total exacto"]}
        values={[
          [85.0, 51.8, 68.2, 78.9],
          [69.9, 93.8, 92.7, 61.0],
          [90.0, 90.0, 100, 80.0],
        ]}
      />
    </div>
  </Frame>
);

const Reading: FC<SlideProps> = (p) => (
  <Frame {...p} section="6 · Resultado" title="La causa: 23 tickets reales entre 476">
    <Fill />
    <Share
      at={10}
      height={70}
      parts={[
        { value: 23, fill: 0, label: "23 reales", top: true },
        { value: 453, fill: 3, label: "453 sintéticos" },
      ]}
    />
    <div style={{ display: "flex", gap: 80, alignItems: "center", marginTop: 70 }}>
      <div style={{ flex: 1.2 }}>
        <In at={40}>
          <div style={{ fontSize: 28, color: C.soft, marginBottom: 20 }}>F1 de campos</div>
        </In>
        <Rows
          at={44}
          max={100}
          unit=""
          labelWidth={250}
          rows={[
            { label: "En sintéticos", value: 97.7, fill: 3 },
            { label: "En reales", value: 78.1, fill: 0 },
          ]}
        />
      </div>
      <div style={{ flex: 0.8, display: "flex", gap: 40 }}>
        <Tile at={66} accent value="+33" label="en campos" />
        <Tile at={76} value="−24" label="en líneas" />
      </div>
    </div>
    <Fill />
    <Takeaway at={90}>No falla la foto: faltan casos en el dataset.</Takeaway>
    <div style={{ height: 34 }} />
  </Frame>
);

const Export: FC<SlideProps> = (p) => (
  <Frame {...p} section="7 · Exportación" title="A 4 bits: de 1,7 GB a 651 MB sin pérdida medible">
    <div style={{ display: "flex", alignItems: "stretch" }}>
      <Box at={8} title="Base + LoRA" sub="16 bits" />
      <Arrow at={16} />
      <Box at={20} title="Fusión" sub="Unsloth" />
      <Arrow at={28} />
      <Box at={32} title="GGUF" sub="llama.cpp" />
      <Arrow at={40} />
      <Box at={44} accent title="Q4_K_M" sub="4 bits + gramática" />
    </div>
    <Fill />
    <Rows
      at={56}
      max={1722}
      unit="MB"
      decimals={0}
      labelWidth={300}
      rows={[
        { label: "16 bits", value: 1722, fill: 1, note: "F1 97,2" },
        { label: "8 bits", value: 928, fill: 2, note: "97,4" },
        { label: "4 bits", value: 651, fill: 0, note: "97,5" },
      ]}
    />
    <Fill />
  </Frame>
);

/** Dónde se ejecuta una parte del modelo. */
const Part: FC<{ name: string; where: string; fast?: boolean; note?: string }> = ({ name, where, fast, note }) => (
  <div style={{ boxSizing: "border-box", height: 118, border: `3px solid ${fast ? C.accent : C.ink}`, backgroundColor: fast ? C.accent : "#fff", color: fast ? "#fff" : C.ink, padding: "14px 22px", display: "flex", justifyContent: "space-between", alignItems: "center" }}>
    <div>
      <div style={{ fontSize: 31, fontWeight: 600 }}>{name}</div>
      {note ? <div style={{ fontSize: 23, color: C.soft }}>{note}</div> : null}
    </div>
    <div style={{ fontFamily: MONO, fontSize: 28 }}>{where}</div>
  </div>
);

const Backends: FC<SlideProps> = (p) => (
  <Frame {...p} section="8 · Inferencia en el móvil" title="Un mismo modelo en CPU, GPU y NPU">
    <div style={{ display: "flex", gap: 50 }}>
      {(
        [
          { name: "CPU", sub: "6 hilos", time: "18,0 s", parts: [{ name: "Imagen", where: "CPU" }, { name: "Texto", where: "CPU" }] },
          { name: "GPU", sub: "OpenCL", time: "13,6 s", parts: [{ name: "Imagen", where: "GPU", fast: true }, { name: "Texto", where: "CPU", note: "en GPU falla" }] },
          { name: "NPU", sub: "Hexagon", time: "3,3 s", parts: [{ name: "Imagen", where: "NPU", fast: true }, { name: "Texto", where: "NPU", fast: true }] },
        ] as const
      ).map((chip, i) => (
        <In key={chip.name} at={10 + i * 18} style={{ flex: 1 }}>
          <div style={{ display: "flex", alignItems: "baseline", justifyContent: "space-between" }}>
            <div style={{ fontFamily: DISPLAY, fontSize: 120, fontWeight: 600, lineHeight: 1, letterSpacing: -3 }}>{chip.name}</div>
            <div style={{ fontFamily: MONO, fontSize: 24, color: C.soft }}>{chip.sub}</div>
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: 10, marginTop: 20 }}>
            {chip.parts.map((part) => (
              <Part key={part.name} {...part} />
            ))}
          </div>
          <div style={{ fontFamily: DISPLAY, fontSize: 84, fontWeight: 600, marginTop: 22, letterSpacing: -2, color: i === 2 ? C.accent : C.ink }}>{chip.time}</div>
          <div style={{ fontSize: 26, color: C.soft }}>por ticket</div>
        </In>
      ))}
    </div>
    <Fill />
    <In at={70}>
      <div style={{ fontSize: 28, color: C.soft, marginBottom: 30 }}>En azul, lo que sale de la CPU.</div>
    </In>
  </Frame>
);

/** Fila apilada: tiempo de la imagen y tiempo de la respuesta. */
const Timing: FC<{ at: number; label: string; image: number; answer: number; ours?: boolean; note: string }> = ({ at, label, image, answer, ours, note }) => {
  const frame = useCurrentFrame();
  const grow = interpolate(frame, [at, at + 30], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const scale = 66 / 18.1;
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 24 }}>
      <div style={{ width: 290, fontSize: 34, textAlign: "right", whiteSpace: "nowrap" }}>{label}</div>
      <div style={{ flex: 1, display: "flex", alignItems: "center", gap: 4 }}>
        <div style={{ width: `${image * scale * grow}%`, height: 84, boxSizing: "border-box", flexShrink: 0, ...FILLS[1] }} />
        <div style={{ width: `${answer * scale * grow}%`, height: 84, boxSizing: "border-box", flexShrink: 0, ...FILLS[2] }} />
        <div style={{ fontFamily: DISPLAY, fontSize: 64, fontWeight: 600, whiteSpace: "nowrap", marginLeft: 20, color: ours ? C.accent : C.ink, opacity: grow }}>{num((image + answer) * grow)} s</div>
        <div style={{ fontSize: 27, color: C.soft, whiteSpace: "nowrap", marginLeft: 16, opacity: grow }}>{note}</div>
      </div>
    </div>
  );
};

const Device: FC<SlideProps> = (p) => (
  <Frame {...p} section="8 · Inferencia en el móvil" title="Con la NPU, un ticket se lee en 3,3 segundos">
    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
      <Legend names={["Imagen", "Respuesta"]} fills={[1, 2]} at={8} />
      <In at={8}>
        <div style={{ fontSize: 26, color: C.soft }}>Galaxy Z Fold7</div>
      </In>
    </div>
    <div style={{ display: "flex", flexDirection: "column", gap: 46, marginTop: 90 }}>
      <Timing at={16} label="CPU" image={12.2} answer={5.8} note="36 tokens/s" />
      <Timing at={26} label="GPU" image={7.6} answer={6.0} note="35 tokens/s" />
      <Timing at={36} label="NPU" image={0.5} answer={2.8} ours note="75 tokens/s" />
    </div>
    <Fill />
    <Takeaway at={66}>
      La imagen pasa de 12 s a <Mark at={76}>medio segundo</Mark>.
    </Takeaway>
    <div style={{ height: 34 }} />
  </Frame>
);

const Demo: FC<SlideProps> = (p) => (
  <Frame {...p} section="Demo" title="Demostración en el móvil">
    <div style={{ display: "flex", gap: 70, flex: 1, minHeight: 0, alignItems: "center" }}>
      <div style={{ flex: 1, display: "flex", flexDirection: "column", gap: 22 }}>
        {["Escanear", "Leer", "Revisar", "Repartir", "Enviar"].map((step, i) => (
          <In key={step} at={10 + i * 8}>
            <div style={{ display: "flex", alignItems: "center", gap: 26 }}>
              <div style={{ width: 76, height: 76, borderRadius: 38, backgroundColor: C.accent, color: "#fff", fontFamily: DISPLAY, fontSize: 42, fontWeight: 600, display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0 }}>
                {i + 1}
              </div>
              <div style={{ fontSize: 46, fontWeight: 600 }}>{step}</div>
            </div>
          </In>
        ))}
      </div>
      <div style={{ display: "flex", gap: 30 }}>
        {["app-captura.png", "app-revision.png", "app-reparto.png"].map((file, i) => (
          <In key={file} at={22 + i * 12}>
            <Img src={staticFile(file)} style={{ height: 660, borderRadius: 18, border: `3px solid ${C.ink}`, display: "block" }} />
          </In>
        ))}
      </div>
    </div>
    <div style={{ height: 24 }} />
  </Frame>
);

/** Inicial de una persona; apagada si no participa en ese producto. */
const Who: FC<{ name: string; off?: boolean }> = ({ name, off }) => (
  <div
    style={{
      width: 52,
      height: 52,
      borderRadius: 26,
      boxSizing: "border-box",
      border: `3px solid ${off ? C.line : C.ink}`,
      backgroundColor: off ? "transparent" : C.ink,
      color: off ? C.line : "#fff",
      fontSize: 27,
      fontWeight: 700,
      display: "flex",
      alignItems: "center",
      justifyContent: "center",
    }}
  >
    {name}
  </div>
);

const Tricount: FC<SlideProps> = (p) => (
  <Frame {...p} section="9 · Uso" title="Del JSON al gasto compartido">
    <Fill />
    <div style={{ display: "flex", alignItems: "center" }}>
      <div style={{ width: 620 }}>
        {(
          [
            ["Cola Cao", true],
            ["Café con leche", false],
            ["Tostadas", false],
          ] as const
        ).map(([product, onlyAna], i) => (
          <In key={product} at={10 + i * 8}>
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", fontSize: 38, padding: "14px 0", borderBottom: `2px solid ${C.line}` }}>
              <div>{product}</div>
              <div style={{ display: "flex", gap: 12 }}>
                <Who name="A" />
                <Who name="E" off={onlyAna} />
              </div>
            </div>
          </In>
        ))}
      </div>
      <Arrow at={40} length={150} />
      <div style={{ flex: 1, display: "flex", gap: 50 }}>
        <Tile at={46} value="9,10 €" label="Ana" />
        <Tile at={54} value="7,50 €" label="Eva" />
      </div>
    </div>
    <Fill />
    <div style={{ display: "flex", alignItems: "stretch", marginBottom: 34 }}>
      <Box at={62} title="Reparto" sub="en céntimos" />
      <Arrow at={70} />
      <Box at={74} title="Vista previa" sub="y confirmación" />
      <Arrow at={82} />
      <Box at={86} accent title="Tricount" sub="opcional" />
    </div>
  </Frame>
);

const End: FC<SlideProps> = (p) => (
  <Frame {...p} section="Conclusiones" title="Un modelo pequeño basta si se le enseña el formato">
    <Fill />
    <div style={{ display: "flex", alignItems: "stretch" }}>
      {(
        [
          ["Dataset", "630", "imágenes"],
          ["Fine-tune", "6 min", "+33 en campos"],
          ["Gramática", "100 %", "JSON válido"],
          ["4 bits", "651 MB", "sin pérdida medible"],
          ["NPU", "3,3 s", "por ticket"],
        ] as const
      ).map(([stage, value, label], i) => (
        <div key={stage} style={{ display: "flex", flex: 1 }}>
          {i > 0 ? <Arrow at={8 + i * 10} length={50} /> : null}
          <Box at={10 + i * 10} accent={i === 4} title={value} sub={label}>
            <div style={{ fontFamily: MONO, fontSize: 22, letterSpacing: 2, textTransform: "uppercase", marginBottom: 8, opacity: 0.8 }}>{stage}</div>
          </Box>
        </div>
      ))}
    </div>
    <Fill />
    <div style={{ display: "flex", alignItems: "flex-end", justifyContent: "space-between", marginBottom: 34 }}>
      <div style={{ maxWidth: 620 }}>
        <Takeaway at={64}>
          Lo siguiente: <Mark at={74}>más tickets reales</Mark>.
        </Takeaway>
      </div>
      <In at={80}>
        <div style={{ fontFamily: DISPLAY, fontSize: 110, fontWeight: 600, lineHeight: 1, letterSpacing: -4, color: C.accent }}>¿Preguntas?</div>
      </In>
      <In at={90}>
        <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 10 }}>
          <div style={{ border: `3px solid ${C.ink}`, backgroundColor: "#fff", padding: 14 }}>
            <Img src={staticFile("qr-repo.svg")} style={{ width: 260, height: 260, display: "block" }} />
          </div>
          <div style={{ fontFamily: MONO, fontSize: 20, letterSpacing: 2, textTransform: "uppercase", color: C.soft }}>Código en GitHub</div>
        </div>
      </In>
    </div>
  </Frame>
);

/** Las diapositivas, en orden. El guion de cada una está en GUION.md. */
export const SLIDES: { name: string; component: FC<SlideProps> }[] = [
  { name: "Portada", component: Title },
  { name: "Motivación", component: Motivation },
  { name: "Planteamiento", component: Problem },
  { name: "Dataset: origen", component: DataSources },
  { name: "Dataset: etiquetas y particiones", component: DataLabels },
  { name: "Label Studio", component: LabelStudio },
  { name: "Aumento de datos", component: Augment },
  { name: "Modelo base", component: Model },
  { name: "Antes de afinar", component: Grammar },
  { name: "Qué es Unsloth", component: UnslothIntro },
  { name: "Fine-tune con Unsloth", component: Unsloth },
  { name: "Hiperparámetros", component: Hyper },
  { name: "Qué aporta cada parte", component: Ablations },
  { name: "Test", component: Test },
  { name: "Lectura del resultado", component: Reading },
  { name: "Exportación", component: Export },
  { name: "Móvil: chips", component: Backends },
  { name: "Móvil: tiempos", component: Device },
  { name: "Demo", component: Demo },
  { name: "Reparto y Tricount", component: Tricount },
  { name: "Conclusiones", component: End },
];
