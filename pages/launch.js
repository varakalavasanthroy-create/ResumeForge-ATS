import { mount } from "./stlite/stlite.js";

const root = document.getElementById("root");
try {
  const response = await fetch("./app.json");
  if (!response.ok) throw new Error("Missing app files");
  const options = await response.json();
  options.pyodideUrl = new URL("./python/pyodide.mjs", import.meta.url).href;
  mount(options, root);
} catch {
  root.textContent = "ResumeForge could not load. Check your connection and reload the page.";
}
