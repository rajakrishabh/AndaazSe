"use strict";

const result = document.getElementById("result");
document.getElementById("run").addEventListener("click", async () => {
  result.textContent = "";
  try {
    const response = await fetch("/api/health", { cache: "no-store" });
    result.textContent = response.ok
      ? response.status + " " + JSON.stringify(await response.json())
      : "Health check failed (HTTP " + response.status + ").";
  } catch {
    result.textContent = "Could not read the health response. Check the local server.";
  }
});
