import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "leaflet/dist/leaflet.css";

import App from "@/App";
import "@/styles/app.css";

const root = document.getElementById("root");
if (!root) {
  throw new Error("elemento #root não encontrado");
}

createRoot(root).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
