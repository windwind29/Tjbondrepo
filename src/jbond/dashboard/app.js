const form = document.querySelector("#inputs");
const positionPicker = document.querySelector("#position-picker");
const statusText = document.querySelector("#status");
const dollar = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
const amount = new Intl.NumberFormat("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const contractStatus = document.querySelector("#contract-status");
const editors = Object.fromEntries(
  ["input", "graph", "output"].map((name) => [name, document.getElementById(name + "-json")]),
);
const downloadButtons = document.querySelectorAll(".download");
const bookPositions = new Map();
let portfolio;
let activePosition = "";
let customTerms;
let latestFormRun;
let calculationId = 0;

function write(id, value) {
  document.getElementById(id).textContent = value;
}

function percent(value, places = 6) {
  return (100 * value).toFixed(places) + "%";
}

function showFields(id, visible) {
  const group = document.getElementById(id);
  group.hidden = !visible;
  for (const field of group.querySelectorAll("input, textarea")) field.disabled = !visible;
}

function syncFields() {
  const solveYield = form.elements.solve.value === "yield";
  const municipal = form.elements.instrument_type.value === "usMunicipal";
  const benchmarkMode = form.elements.benchmark_mode.value;
  showFields("quote-input", solveYield);
  showFields("yield-input", !solveYield);
  showFields("call-schedule-field", municipal);
  document.querySelector("#benchmark-fields").hidden = municipal;
  form.elements.benchmark_mode.disabled = municipal;
  showFields("benchmark-quote", !municipal && benchmarkMode === "same_bond");
  showFields("benchmark-yield", !municipal && benchmarkMode === "yield");
  document.querySelector("#instrument-type-field").hidden = Boolean(activePosition);
  for (const field of form.querySelectorAll("[data-term]")) field.readOnly = Boolean(activePosition);
}

function render(result) {
  const municipal = "yield_to_maturity" in result;
  write("yield-label", municipal ? "Yield to maturity" : "Street yield");
  write("street-yield", percent(municipal ? result.yield_to_maturity : result.yield));
  write("clean-price", result.clean.toFixed(6));
  write("spread-label", municipal ? "Yield to worst" : "Benchmark spread");
  if (municipal) {
    write("spread", percent(result.yield_to_worst));
    write("benchmark-result", (result.workout_type === "call" ? "Call" : "Maturity") + " · " + result.workout_date);
    write("first-call-yield", result.yield_to_call === null ? "—" : percent(result.yield_to_call));
  } else {
    write("spread", result.spread_bp === null ? "—" : result.spread_bp.toFixed(2) + " bp");
    write("benchmark-result", result.benchmark === null ? "No benchmark selected" : "Benchmark " + percent(result.benchmark));
  }
  for (const field of document.querySelectorAll(".muni-result")) field.hidden = !municipal;
  write("risk-label", municipal ? "Yield & risk to maturity" : "Yield & risk");
  write("cash-flow-note", municipal ? "Scheduled payments to maturity, in USD" : "Payments after settlement, in USD");
  write("annual", percent(result.annual_yield));
  write("current", percent(result.current_yield, 3));
  write("duration", result.modified_duration.toFixed(3));
  write("risk", result.par_risk.toFixed(3));
  write("convexity", (result.convexity / 100).toFixed(3));
  write("dv01", dollar.format(result.dv01));
  write("invoice-face", dollar.format(result.face));
  write("principal", dollar.format(result.principal));
  write("accrued", dollar.format(result.accrued_cash));
  write("dirty", result.dirty.toFixed(6));
  write("invoice", dollar.format(result.invoice));
  write("flow-count", result.cash_flows.length + " payments");
  const rows = result.cash_flows.map((flow) => {
    const row = document.createElement("tr");
    for (const value of [flow.payment_date, flow.kind, flow.accrual_start, flow.accrual_end, amount.format(flow.amount)]) {
      row.insertCell().textContent = value;
    }
    return row;
  });
  document.querySelector("#flows").replaceChildren(...rows);
}

function setFormValues(values) {
  for (const [name, value] of Object.entries(values)) form.elements[name].value = value;
}

function selectPosition(cusip) {
  if (cusip) {
    const position = bookPositions.get(cusip);
    if (!activePosition) {
      customTerms = Object.fromEntries(
        [...form.querySelectorAll("[name]")].filter((field) => field !== positionPicker)
          .map((field) => [field.name, field.value]),
      );
    }
    setFormValues({
      instrument_type: "usMunicipal",
      solve: "yield",
      quote: portfolio.quotes[cusip].value,
      settlement: portfolio.settlementDate,
      issue: position.issueDate,
      maturity: position.maturityDate,
      accrual_start: position.accrualStart ?? "",
      first_coupon_date: position.firstCouponDate ?? "",
      penultimate_coupon_date: position.penultimateCouponDate ?? "",
      coupon: (100 * position.couponRate).toFixed(6).replace(/0+$/, "").replace(/\.$/, ""),
      face: position.faceAmount,
      call_schedule: position.callSchedule.map((call) => call.date + ", " + call.price).join("\n"),
    });
  } else if (customTerms) {
    setFormValues(customTerms);
  }
  activePosition = cusip;
  positionPicker.value = cusip;
  syncFields();
  calculate();
}

async function loadPortfolio() {
  try {
    const response = await fetch("portfolio");
    portfolio = await response.json();
    if (!response.ok) throw new Error(portfolio.error || "Could not load the portfolio.");
    write("portfolio-settlement", "Settlement · " + portfolio.settlementDate);
    const rows = portfolio.positions.map((position) => {
      const cusip = position.positionId;
      const pricing = portfolio.results[cusip].pricing;
      bookPositions.set(cusip, position);
      positionPicker.add(new Option(cusip, cusip));
      const row = document.createElement("tr");
      const symbol = document.createElement("button");
      symbol.type = "button";
      symbol.className = "text-button cusip-button";
      symbol.textContent = cusip;
      symbol.addEventListener("click", () => {
        showView("analytics");
        selectPosition(cusip);
        positionPicker.focus();
      });
      row.insertCell().append(symbol);
      for (const value of [
        position.maturityDate, percent(position.couponRate, 3),
        pricing.clean.toFixed(3), pricing.dirty.toFixed(6), percent(pricing.yield_to_maturity),
        pricing.yield_to_call === null ? "—" : percent(pricing.yield_to_call),
        percent(pricing.yield_to_worst), pricing.workout_date,
      ]) {
        row.insertCell().textContent = value;
      }
      const workout = document.createElement("span");
      workout.className = "workout-badge";
      workout.dataset.workout = pricing.workout_type;
      workout.textContent = pricing.workout_type === "call" ? "Call" : "Maturity";
      row.insertCell().append(workout);
      return row;
    });
    document.querySelector("#portfolio-rows").replaceChildren(...rows);
    write("portfolio-status", rows.length + " positions");
  } catch (error) {
    write("portfolio-status", error.message);
  }
}

async function post(path, payload) {
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || "Calculation failed.");
  return result;
}

function syncDownloads() {
  for (const button of downloadButtons) {
    button.disabled = !editors[button.dataset.document].value.trim();
  }
}

function loadFormContracts() {
  for (const [name, editor] of Object.entries(editors)) {
    editor.value = JSON.stringify(latestFormRun[name], null, 2);
  }
  contractStatus.textContent = "";
  delete contractStatus.dataset.error;
  syncDownloads();
}

function readDocument(name) {
  try {
    return JSON.parse(editors[name].value);
  } catch {
    throw new Error(`${name === "input" ? "Input" : "Graph"} JSON could not be parsed. Check its syntax.`);
  }
}

async function runContracts() {
  const button = document.querySelector("#run-contracts");
  button.disabled = true;
  contractStatus.textContent = "Running contracts…";
  delete contractStatus.dataset.error;
  try {
    const result = await post("execute", {
      input: readDocument("input"),
      graph: readDocument("graph"),
    });
    editors.output.value = JSON.stringify(result, null, 2);
    contractStatus.textContent = "Run completed.";
    syncDownloads();
  } catch (error) {
    contractStatus.textContent = error.message;
    contractStatus.dataset.error = "true";
  } finally {
    button.disabled = false;
  }
}

async function calculate() {
  const button = document.querySelector("#calculate");
  const results = document.querySelector("#results");
  if (!form.reportValidity()) return;
  const runId = ++calculationId;
  button.disabled = true;
  results.setAttribute("aria-busy", "true");
  statusText.textContent = "";
  delete statusText.dataset.error;
  try {
    const run = await post("dashboard-run", Object.fromEntries(new FormData(form)));
    if (runId !== calculationId) return;
    const firstRun = !latestFormRun;
    latestFormRun = run;
    document.querySelector("#load-form-run").disabled = false;
    if (firstRun) loadFormContracts();
    results.hidden = false;
    render(run.summary);
  } catch (error) {
    if (runId !== calculationId) return;
    results.hidden = true;
    statusText.textContent = error.message;
    statusText.dataset.error = "true";
  } finally {
    if (runId === calculationId) {
      results.setAttribute("aria-busy", "false");
      button.disabled = false;
    }
  }
}

const viewButtons = document.querySelectorAll("[data-view]");
function showView(view) {
  for (const option of viewButtons) {
    const active = option.dataset.view === view;
    option.setAttribute("aria-pressed", String(active));
    document.getElementById(option.dataset.view).hidden = !active;
  }
}

for (const button of viewButtons) {
  button.addEventListener("click", () => showView(button.dataset.view));
}
document.querySelector("#run-contracts").addEventListener("click", runContracts);
document.querySelector("#load-form-run").addEventListener("click", loadFormContracts);
for (const editor of Object.values(editors)) editor.addEventListener("input", syncDownloads);
for (const button of downloadButtons) {
  button.addEventListener("click", () => {
    const name = button.dataset.document;
    const file = new Blob([editors[name].value], { type: "application/json" });
    const url = URL.createObjectURL(file);
    const link = document.createElement("a");
    link.href = url;
    link.download = name + ".json";
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  });
}

form.addEventListener("change", syncFields);
positionPicker.addEventListener("change", () => selectPosition(positionPicker.value));
form.addEventListener("submit", (event) => {
  event.preventDefault();
  calculate();
});
document.querySelector("#reset-example").addEventListener("click", () => {
  form.reset();
  activePosition = "";
  customTerms = undefined;
  syncFields();
  calculate();
});
syncFields();
calculate();
loadPortfolio();
