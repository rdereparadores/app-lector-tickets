import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App, Print } from "./App";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    {new URLSearchParams(window.location.search).has("pdf") ? <Print /> : <App />}
  </StrictMode>,
);
