const form = document.querySelector("#inputs");
const statusText = document.querySelector("#status");
const canvas = document.querySelector("#chart");
const dollar = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
const amount = new Intl.NumberFormat("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
let latestResult;

function write(id, value) {
  document.getElementById(id).textContent = value;
}

function percent(value, places = 6) {
  return (100 * value).toFixed(places) + "%";
}

function showFields(id, visible) {
  const group = document.getElementById(id);
  group.hidden = !visible;
  for (const field of group.querySelectorAll("input")) field.disabled = !visible;
}

function syncFields() {
  const solveYield = form.elements.solve.value === "yield";
  const benchmarkMode = form.elements.benchmark_mode.value;
  showFields("quote-input", solveYield);
  showFields("yield-input", !solveYield);
  showFields("benchmark-quote", benchmarkMode === "same_bond");
  showFields("benchmark-yield", benchmarkMode === "yield");
}

function drawCurve(result) {
  const width = canvas.clientWidth;
  const height = canvas.clientHeight;
  if (!width || !height) return;
  const ratio = window.devicePixelRatio || 1;
  canvas.width = width * ratio;
  canvas.height = height * ratio;
  const context = canvas.getContext("2d");
  context.scale(ratio, ratio);
  context.font = "11px system-ui";
  const left = 52;
  const right = width - 12;
  const top = 9;
  const bottom = height - 28;
  const [minYield, maxPrice] = result.chart[0];
  const [maxYield, minPrice] = result.chart.at(-1);
  const yPadding = (maxPrice - minPrice) * 0.10;
  const x = (rate) => left + (rate - minYield) * (right - left) / (maxYield - minYield);
  const y = (price) => top + (maxPrice + yPadding - price) * (bottom - top) / (maxPrice - minPrice + 2 * yPadding);

  context.textAlign = "right";
  context.textBaseline = "middle";
  for (let i = 0; i <= 4; i++) {
    const price = maxPrice + yPadding - i * (maxPrice - minPrice + 2 * yPadding) / 4;
    const row = y(price);
    context.strokeStyle = "#dce7df";
    context.beginPath();
    context.moveTo(left, row);
    context.lineTo(right, row);
    context.stroke();
    context.fillStyle = "#50655b";
    context.fillText(price.toFixed(2), left - 8, row);
  }
  context.textAlign = "center";
  for (let i = 0; i <= 4; i++) {
    const rate = minYield + i * (maxYield - minYield) / 4;
    context.fillText(percent(rate, 2), x(rate), height - 10);
  }

  const curve = new Path2D();
  result.chart.forEach(([rate, price], index) => {
    if (index === 0) curve.moveTo(x(rate), y(price));
    else curve.lineTo(x(rate), y(price));
  });
  const area = new Path2D(curve);
  area.lineTo(right, bottom);
  area.lineTo(left, bottom);
  area.closePath();
  const gradient = context.createLinearGradient(0, top, 0, bottom);
  gradient.addColorStop(0, "#ceecd8");
  gradient.addColorStop(1, "#eff8f2");
  context.fillStyle = gradient;
  context.fill(area);
  context.lineWidth = 2.2;
  context.strokeStyle = "#247454";
  context.stroke(curve);

  const pointX = x(result.yield);
  const pointY = y(result.clean);
  context.setLineDash([3, 4]);
  context.lineWidth = 1;
  context.beginPath();
  context.moveTo(pointX, bottom);
  context.lineTo(pointX, pointY);
  context.stroke();
  context.setLineDash([]);
  context.beginPath();
  context.arc(pointX, pointY, 5, 0, Math.PI * 2);
  context.fillStyle = "#194c34";
  context.fill();
  context.strokeStyle = "#fff";
  context.lineWidth = 2;
  context.stroke();
}

function render(result) {
  write("street-yield", percent(result.yield));
  write("clean-price", result.clean.toFixed(6));
  write("spread", result.spread_bp === null ? "—" : result.spread_bp.toFixed(2) + " bp");
  write("benchmark-result", result.benchmark === null ? "No benchmark selected" : "Benchmark " + percent(result.benchmark));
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
  write("chart-point", percent(result.yield, 4) + " · " + result.clean.toFixed(3));
  write("flow-count", result.cash_flows.length + " payments");
  const rows = result.cash_flows.map((flow) => {
    const row = document.createElement("tr");
    for (const value of [flow.payment_date, flow.kind, flow.accrual_start, flow.accrual_end, amount.format(flow.amount)]) {
      row.insertCell().textContent = value;
    }
    return row;
  });
  document.querySelector("#flows").replaceChildren(...rows);
  canvas.setAttribute("aria-label", "Clean price decreases as yield rises. Selected yield " + percent(result.yield) + " at clean price " + result.clean.toFixed(6));
  latestResult = result;
  drawCurve(result);
}

async function calculate() {
  const button = document.querySelector("#calculate");
  const results = document.querySelector("#results");
  if (button.disabled || !form.reportValidity()) return;
  button.disabled = true;
  results.setAttribute("aria-busy", "true");
  statusText.textContent = "";
  delete statusText.dataset.error;
  try {
    const response = await fetch("calculate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(Object.fromEntries(new FormData(form))),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || "Calculation failed.");
    results.hidden = false;
    render(result);
  } catch (error) {
    results.hidden = true;
    latestResult = undefined;
    statusText.textContent = error.message;
    statusText.dataset.error = "true";
  } finally {
    results.setAttribute("aria-busy", "false");
    button.disabled = false;
  }
}

form.addEventListener("change", syncFields);
form.addEventListener("submit", (event) => {
  event.preventDefault();
  calculate();
});
document.querySelector("#reset-example").addEventListener("click", () => {
  form.reset();
  syncFields();
  calculate();
});
new ResizeObserver(() => {
  if (latestResult) drawCurve(latestResult);
}).observe(canvas);
syncFields();
calculate();
