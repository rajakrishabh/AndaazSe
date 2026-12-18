"use strict";

const byId = id => document.getElementById(id);
const drop = byId("drop");
const input = byId("file");
const choose = byId("choose");
const remove = byId("remove");
const upload = byId("upload");
const progress = byId("progress");
const statusText = byId("status");
const language = byId("language");
let selected = null;
const types = {
  mp3: ["audio/mpeg", "audio/mp3", "audio/x-mp3"],
  wav: ["audio/wav", "audio/x-wav", "audio/wave", "audio/vnd.wave"]
};

function validationError(files) {
  if (files.length !== 1) return "Choose one audio file at a time.";
  const file = files[0];
  const extension = /\.(mp3|wav)$/i.exec(file.name)?.[1].toLowerCase();
  if (!extension) return "Choose an MP3 or WAV file.";
  if (!file.size) return "This file is empty. Choose another recording.";
  if (file.size > 25 * 1024 ** 2) return "This file exceeds 25 MiB. Choose a smaller recording.";
  if (file.type && file.type !== "application/octet-stream" && !types[extension].includes(file.type)) {
    return "The reported file type doesn’t match its extension. Choose another MP3 or WAV.";
  }
  return "";
}

function display(file) {
  selected = file;
  upload.hidden = !file;
  byId("empty").hidden = Boolean(file);
  byId("selection").hidden = remove.hidden = !file;
  byId("filename").textContent = file?.name ?? "";
  byId("size").textContent = file ? file.size.toLocaleString("en-IN") + " bytes" : "";
  choose.textContent = file ? "Change file" : "Choose file";
  statusText.textContent = file ? "Ready to save locally." : "Selection cleared.";
}

function selectFiles(files) {
  const error = validationError(files);
  byId("error").textContent = error;
  if (!error) display(files[0]);
}

choose.addEventListener("click", () => input.click());
input.addEventListener("change", () => {
  if (input.files.length) selectFiles(input.files);
  input.value = "";
});
remove.addEventListener("click", () => {
  byId("error").textContent = "";
  display(null);
  choose.focus();
});

// Keep dropped files from navigating away from the preview.
for (const event of ["dragover", "drop"]) {
  window.addEventListener(event, e => e.preventDefault());
}
drop.addEventListener("dragover", () => drop.classList.add("over"));
drop.addEventListener("dragleave", e => {
  if (!drop.contains(e.relatedTarget)) drop.classList.remove("over");
});
drop.addEventListener("drop", e => {
  drop.classList.remove("over");
  if (!choose.disabled) selectFiles(e.dataTransfer.files);
});

const jobUrl = id => "/api/jobs/" + encodeURIComponent(id);
const headers = {"X-Andaaz-Request": "1"};

async function refreshJobs() {
  const response = await fetch("/api/jobs", {cache: "no-store"});
  if (!response.ok) throw new Error();
  const jobs = await response.json();
  byId("jobs").replaceChildren();
  byId("saved").hidden = !jobs.length;
  for (const job of jobs) {
    const item = document.createElement("li");
    const label = document.createElement("span");
    label.textContent = job.format.toUpperCase() + " · " + (job.language === "hi-IN" ? "Hindi" : "English")
      + " · " + job.duration.toFixed(2) + " s · " + new Date(job.created * 1000).toLocaleString();
    const del = document.createElement("button");
    del.textContent = "Delete";
    del.setAttribute("aria-label", "Delete " + label.textContent);
    del.onclick = async () => {
      if (!window.confirm("Delete this local recording and its job record?")) return;
      del.disabled = true;
      try {
        const result = await fetch(jobUrl(job.id), {method: "DELETE", headers});
        if (!result.ok) throw new Error();
        item.remove();
        byId("saved").hidden = !byId("jobs").childElementCount;
        statusText.textContent = "Local recording deleted.";
        byId("error").textContent = "";
      } catch {
        del.disabled = false;
        byId("error").textContent = "Could not confirm deletion. Refresh to check saved recordings.";
      }
    };
    item.append(label, del);
    byId("jobs").append(item);
  }
}

upload.onclick = () => {
  if (!selected || upload.disabled) return;
  const form = new FormData();
  form.append("language", language.value);
  form.append("file", selected);
  const xhr = new XMLHttpRequest();
  const controls = [choose, remove, upload, language];
  byId("error").textContent = "";
  statusText.textContent = "Uploading to this device…";
  controls.forEach(control => control.disabled = true);
  progress.removeAttribute("value");
  progress.hidden = false;
  xhr.upload.onprogress = event => {
    if (!event.lengthComputable) return;
    progress.value = 100 * event.loaded / event.total;
    statusText.textContent = "Uploading " + Math.floor(progress.value) + "%";
  };
  xhr.upload.onload = () => {
    progress.hidden = true;
    statusText.textContent = "Checking audio…";
  };
  xhr.onloadend = async () => {
    progress.hidden = true;
    controls.forEach(control => control.disabled = false);
    statusText.textContent = "";
    if (xhr.status !== 201) {
      byId("error").textContent = xhr.response?.detail || "Upload interrupted. Refresh to check saved recordings.";
      return;
    }
    display(null);
    statusText.textContent = "Recording saved locally.";
    choose.focus();
    try {
      await refreshJobs();
    } catch {
      byId("error").textContent = "Could not refresh saved recordings. Reload the page.";
    }
  };
  xhr.open("POST", "/api/uploads");
  xhr.setRequestHeader("X-Andaaz-Request", "1");
  xhr.responseType = "json";
  xhr.timeout = 95000;
  xhr.send(form);
};

if (location.protocol === "http:") {
  refreshJobs().catch(() => byId("error").textContent = "Could not load saved recordings.");
} else {
  upload.disabled = true;
  byId("error").textContent = "Open the local FastAPI server to save recordings.";
}
