import "@fontsource/ibm-plex-sans-arabic/arabic-300.css";
import "@fontsource/ibm-plex-sans-arabic/arabic-400.css";
import "@fontsource/ibm-plex-sans-arabic/arabic-600.css";
import "@fontsource/ibm-plex-sans-arabic/latin-300.css";
import "@fontsource/ibm-plex-sans-arabic/latin-400.css";
import "@fontsource/ibm-plex-sans-arabic/latin-600.css";
import "@fontsource/ibm-plex-mono/latin-400.css";
import "./styles/app.css";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { currentLook } from "./app/appearance";
import { setLocale } from "./i18n";

const root = document.getElementById("root");
if (!root) throw new Error("The page has no root element.");

void setLocale(currentLook().locale).then(async () => {
  const { App } = await import("./app/router");
  createRoot(root).render(
    <StrictMode>
      <App />
    </StrictMode>,
  );
});
