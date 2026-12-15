import { Thumbnail } from "@remotion/player";
import { type FC, useCallback, useEffect, useState } from "react";
import { SLIDES } from "./slides";
import { C, DURATION, FPS } from "./ui";

/** Diapositiva inicial: la que diga la URL (`#4`), para poder recargar sin perder el sitio. */
const fromHash = (): number => {
  const wanted = Number.parseInt(window.location.hash.slice(1), 10);
  return Number.isFinite(wanted) ? Math.min(Math.max(wanted - 1, 0), SLIDES.length - 1) : 0;
};

const NEXT = new Set(["ArrowRight", "ArrowDown", "PageDown", " ", "Enter"]);
const PREVIOUS = new Set(["ArrowLeft", "ArrowUp", "PageUp", "Backspace"]);

/** Todas las diapositivas terminadas, una por página: `?pdf` en la dirección, para imprimir a PDF. */
export const Print: FC = () => (
  <>
    <style>{"@page { size: 1920px 1080px; margin: 0; } html, body, #root { height: auto !important; overflow: visible !important; }"}</style>
    {SLIDES.map((slide, index) => (
      <div key={slide.name} style={{ width: 1920, height: 1080, overflow: "hidden", breakAfter: "page", breakInside: "avoid" }}>
        <Thumbnail
          component={slide.component}
          durationInFrames={DURATION}
          fps={FPS}
          compositionWidth={1920}
          compositionHeight={1080}
          frameToDisplay={DURATION - 1}
          inputProps={{ n: index + 1, total: SLIDES.length }}
          style={{ width: 1920, height: 1080 }}
        />
      </div>
    ))}
  </>
);

export const App: FC = () => {
  // `forward` decide si la diapositiva entra animada o se enseña ya terminada (al volver atrás).
  const [state, setState] = useState({ index: fromHash(), forward: true, replay: 0 });
  const [clock, setClock] = useState({ id: "", frame: 0 });
  const id = `${state.index}-${state.replay}-${state.forward}`;
  const [blank, setBlank] = useState(false);

  const go = useCallback((step: number) => {
    setState((current) => {
      const index = Math.min(Math.max(current.index + step, 0), SLIDES.length - 1);
      return index === current.index ? current : { index, forward: step > 0, replay: current.replay };
    });
  }, []);

  useEffect(() => {
    window.history.replaceState(null, "", `#${state.index + 1}`);
  }, [state.index]);

  // El fotograma sale del reloj, no de un reproductor: así la animación no depende de los
  // permisos de reproducción del navegador y nunca se queda a medias.
  useEffect(() => {
    if (!state.forward) return;
    const start = performance.now();
    let request = 0;
    const tick = () => {
      const next = Math.min(Math.floor(((performance.now() - start) / 1000) * FPS), DURATION - 1);
      setClock({ id, frame: next });
      if (next < DURATION - 1) request = requestAnimationFrame(tick);
    };
    request = requestAnimationFrame(tick);
    // Si la pestaña está en segundo plano no hay fotogramas de animación: un reloj lo cubre.
    const timer = window.setInterval(tick, 250);
    return () => {
      cancelAnimationFrame(request);
      window.clearInterval(timer);
    };
  }, [id, state.forward]);

  useEffect(() => {
    const onHash = () => setState((c) => ({ index: fromHash(), forward: true, replay: c.replay + 1 }));
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (NEXT.has(event.key)) go(1);
      else if (PREVIOUS.has(event.key)) go(-1);
      else if (event.key === "Home") setState((c) => ({ index: 0, forward: true, replay: c.replay + 1 }));
      else if (event.key === "End") setState((c) => ({ index: SLIDES.length - 1, forward: true, replay: c.replay + 1 }));
      else if (event.key === "r" || event.key === "R") setState((c) => ({ ...c, forward: true, replay: c.replay + 1 }));
      else if (event.key === "f" || event.key === "F" || event.key === "F5") {
        if (document.fullscreenElement) void document.exitFullscreen();
        else void document.documentElement.requestFullscreen();
      } else if (event.key === "b" || event.key === "B" || event.key === ".") setBlank((value) => !value);
      else return;
      event.preventDefault();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [go]);

  const slide = SLIDES[state.index];
  // Hasta el primer tic del reloj: al avanzar, el principio; al volver, la diapositiva terminada.
  const frame = clock.id === id ? clock.frame : state.forward ? 0 : DURATION - 1;
  return (
    <div
      onClick={(event) => go(event.clientX < window.innerWidth / 3 ? -1 : 1)}
      style={{ height: "100%", display: "flex", alignItems: "center", justifyContent: "center", cursor: "default", position: "relative" }}
    >
      <div style={{ width: "min(100vw, calc(100vh * 16 / 9))", aspectRatio: "16 / 9", position: "relative" }}>
        <Thumbnail
          key={state.index}
          component={slide.component}
          durationInFrames={DURATION}
          fps={FPS}
          compositionWidth={1920}
          compositionHeight={1080}
          frameToDisplay={frame}
          inputProps={{ n: state.index + 1, total: SLIDES.length }}
          style={{ width: "100%", height: "100%" }}
        />
        <div style={{ position: "absolute", left: 0, bottom: 0, height: 5, width: `${((state.index + 1) / SLIDES.length) * 100}%`, backgroundColor: C.accent, transition: "width 300ms" }} />
      </div>
      {blank ? <div style={{ position: "absolute", inset: 0, backgroundColor: "#000" }} /> : null}
    </div>
  );
};
