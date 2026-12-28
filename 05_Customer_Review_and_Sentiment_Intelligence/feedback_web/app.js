const byId = (id) => document.getElementById(id);
const modelNames = { tfidf: "TF–IDF", gru: "GRU" };
const examples = {
  complaint: "The box arrived open and the bottle leaked all over the rest of my order.",
  mixed: "I liked how the product felt, but the scent was much stronger than I expected. I ended up giving it away.",
  positive: "Leaves my hair soft and the scent is subtle. I'd buy it again.",
};
const pageSize = 8;
let threshold = 0.5;
let maxUpload = 2 * 1024 * 1024;
let batch = null;
let page = 1;

for (const button of document.querySelectorAll("[data-view]")) {
  button.addEventListener("click", () => {
    const mode = button.dataset.view;
    for (const tab of document.querySelectorAll("[data-view]")) {
      tab.setAttribute("aria-pressed", String(tab.dataset.view === mode));
    }
    byId("single").hidden = mode !== "single";
    byId("batch").hidden = mode !== "batch";
  });
}

async function request(path, options) {
  const response = await fetch(path, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "The request could not be completed.");
  return data;
}

function setError(id, message) {
  const element = byId(id);
  element.textContent = message;
  element.hidden = !message;
}

function scoreLabel(value) {
  const text = (value * 100).toFixed(1) + "%";
  return value < threshold && text === (threshold * 100).toFixed(1) + "%" ? "<" + text : text;
}

function renderDecision(element, prediction) {
  const negative = prediction.label === "negative";
  element.textContent = negative ? "Likely complaint" : "Positive";
  element.classList.toggle("negative", negative);
}

function renderReview(result) {
  for (const [key, prediction] of Object.entries(result.models)) {
    const card = byId("score-" + key);
    card.classList.toggle("is-negative", prediction.label === "negative");
    card.querySelector(".score-value").textContent = scoreLabel(prediction.score);
    card.querySelector("progress").value = prediction.score;
    renderDecision(card.querySelector(".decision"), prediction);
  }
  const negativeCount = Object.values(result.models).filter((prediction) => prediction.label === "negative").length;
  const outcome = byId("review-outcome");
  outcome.textContent = [
    "Both models scored this review positive.",
    "The models disagree on whether to flag this review.",
    "Both models flagged a likely complaint.",
  ][negativeCount];
  outcome.classList.toggle("attention", negativeCount > 0);
  const detail = result.truncated
    ? "Used the first " + result.retained_tokens + " of " + result.token_count + " tokens. The ending was truncated."
    : "Used " + (result.retained_tokens === 1 ? "the only token." : "all " + result.retained_tokens + " tokens.");
  byId("token-details").textContent = detail + (result.gru_unknown_tokens
    ? " GRU mapped " + result.gru_unknown_tokens + " to its unknown token."
    : "");
  byId("single-status").hidden = true;
  byId("single-results").hidden = false;
}

function resetReview(message) {
  byId("single-results").hidden = true;
  byId("single-status").hidden = false;
  byId("single-status").textContent = message;
}

async function runReview() {
  const input = byId("review-text");
  const button = byId("run-review");
  if (button.disabled) return;
  setError("review-error", "");
  input.removeAttribute("aria-invalid");
  if (!input.value.trim()) {
    resetReview("Analyze a review to compare scores.");
    setError("review-error", "Enter a review to score.");
    input.setAttribute("aria-invalid", "true");
    input.focus();
    return;
  }
  button.disabled = true;
  input.readOnly = true;
  byId("clear-review").disabled = true;
  for (const example of document.querySelectorAll("[data-example]")) example.disabled = true;
  resetReview("Scoring with TF–IDF and GRU…");
  try {
    renderReview(await request("/api/review", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: input.value }),
    }));
  } catch (error) {
    resetReview("Analyze a review to compare scores.");
    setError("review-error", error.message);
    input.setAttribute("aria-invalid", "true");
  } finally {
    button.disabled = false;
    input.readOnly = false;
    byId("clear-review").disabled = false;
    for (const example of document.querySelectorAll("[data-example]")) example.disabled = false;
  }
}

byId("review-form").addEventListener("submit", (event) => {
  event.preventDefault();
  runReview();
});
byId("review-text").addEventListener("input", () => {
  setError("review-error", "");
  byId("review-text").removeAttribute("aria-invalid");
  resetReview("Analyze this review to update the scores.");
});
byId("clear-review").addEventListener("click", () => {
  byId("review-text").value = "";
  byId("review-text").dispatchEvent(new Event("input"));
  byId("review-text").focus();
});
for (const button of document.querySelectorAll("[data-example]")) {
  button.addEventListener("click", () => {
    byId("review-text").value = examples[button.dataset.example];
    runReview();
  });
}

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function renderQueue() {
  if (!batch) return;
  const model = byId("rank-by").value;
  const flagged = batch.queues[model];
  const showAll = byId("show-rows").value === "all";
  const visible = showAll
    ? [...batch.reviews].sort((a, b) => b.models[model].score - a.models[model].score || a.row - b.row)
    : flagged.map((number) => batch.byRow.get(number));
  const totalPages = Math.max(1, Math.ceil(visible.length / pageSize));
  page = Math.min(page, totalPages);
  const start = (page - 1) * pageSize;
  const body = byId("queue-body");
  body.replaceChildren();
  for (const [index, review] of visible.slice(start, start + pageSize).entries()) {
    const row = element("tr");
    const reviewCell = element("td");
    reviewCell.append(
      element("span", "", review.excerpt + (review.excerpt_cut ? "…" : "")),
      element("small", "table-review-meta", "CSV row " + review.row
        + (review.truncated ? " · Truncated to " + review.retained_tokens + " tokens" : "")),
    );
    row.append(element("td", "", String(start + index + 1)), reviewCell);
    for (const key of Object.keys(modelNames)) {
      const score = review.models[key];
      const cell = element("td", "table-score");
      const decision = element("span", "decision");
      renderDecision(decision, score);
      cell.append(
        element("span", "table-model", modelNames[key]),
        element("strong", "", scoreLabel(score.score)),
        decision,
      );
      row.append(cell);
    }
    body.append(row);
  }
  byId("flagged-label").textContent = "Flagged by " + modelNames[model];
  byId("batch-flagged").textContent = flagged.length.toLocaleString();
  byId("queue-description").textContent = (showAll ? "All scored reviews · " : "Flagged reviews · ")
    + modelNames[model] + " negative score, highest first.";
  byId("queue-table").hidden = visible.length === 0;
  byId("queue-empty").hidden = visible.length > 0;
  byId("pagination").hidden = visible.length <= pageSize;
  byId("page-details").textContent = visible.length
    ? "Showing " + (start + 1) + "–" + Math.min(start + pageSize, visible.length) + " of " + visible.length
    : "";
  byId("prev-page").disabled = page === 1;
  byId("next-page").disabled = page === totalPages;
}

async function runBatch(useExample) {
  const upload = byId("csv-file");
  const submit = byId("run-csv");
  const sample = byId("run-sample");
  const status = byId("batch-status");
  if (submit.disabled) return;
  setError("batch-error", "");
  upload.removeAttribute("aria-invalid");
  const file = upload.files[0];
  if (!useExample && (!file || !file.size || file.size > maxUpload)) {
    setError("batch-error", "Choose a nonempty CSV up to 2 MiB.");
    upload.setAttribute("aria-invalid", "true");
    upload.focus();
    return;
  }
  submit.disabled = sample.disabled = upload.disabled = true;
  status.textContent = "Scoring reviews…";
  byId("batch-results").hidden = true;
  try {
    let source = file;
    if (useExample) {
      const response = await fetch("/example_reviews.csv");
      if (!response.ok) throw new Error("The example CSV could not be loaded.");
      source = await response.blob();
    }
    batch = await request("/api/batch", { method: "POST", headers: { "Content-Type": "text/csv" }, body: source });
    batch.byRow = new Map(batch.reviews.map((review) => [review.row, review]));
    page = 1;
    byId("batch-count").textContent = batch.reviews.length.toLocaleString();
    byId("batch-disagreements").textContent = batch.disagreements.toLocaleString();
    status.textContent = (useExample ? "Example CSV" : file.name) + " · "
      + batch.reviews.length.toLocaleString() + " scored"
      + (batch.skipped ? " · " + batch.skipped.toLocaleString()
        + (batch.skipped === 1 ? " empty row skipped" : " empty rows skipped") : "");
    renderQueue();
    byId("batch-results").hidden = false;
  } catch (error) {
    batch = null;
    status.textContent = "";
    setError("batch-error", error.message);
    upload.setAttribute("aria-invalid", "true");
  } finally {
    submit.disabled = sample.disabled = upload.disabled = false;
  }
}

byId("batch-form").addEventListener("submit", (event) => {
  event.preventDefault();
  runBatch(false);
});
byId("run-sample").addEventListener("click", () => runBatch(true));
byId("csv-file").addEventListener("change", () => {
  setError("batch-error", "");
  byId("csv-file").removeAttribute("aria-invalid");
  byId("batch-status").textContent = "";
  byId("batch-results").hidden = true;
  batch = null;
});
for (const id of ["rank-by", "show-rows"]) {
  byId(id).addEventListener("change", () => {
    page = 1;
    renderQueue();
  });
}
byId("prev-page").addEventListener("click", () => { page--; renderQueue(); });
byId("next-page").addEventListener("click", () => { page++; renderQueue(); });

async function initialize() {
  try {
    const info = await request("/api/info");
    threshold = info.negative_threshold;
    maxUpload = info.max_upload_bytes;
    byId("cutoff-value").textContent = (threshold * 100).toFixed(0) + "%";
    byId("ready-text").textContent = "Models ready";
    byId("ready-indicator").classList.add("ready");
    if (!byId("review-text").value) {
      byId("review-text").value = examples.complaint;
      await runReview();
    }
  } catch (error) {
    byId("ready-text").textContent = "Models unavailable";
    byId("ready-indicator").classList.add("error-state");
    setError("review-error", error.message);
  }
}
initialize();
