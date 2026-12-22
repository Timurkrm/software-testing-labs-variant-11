"use strict";

const form = document.querySelector("#trip");
const result = document.querySelector("#result");
const empty = document.querySelector("#empty");
const errorLabel = document.querySelector("#error");
const buttons = form.querySelectorAll("button");
const rubles = new Intl.NumberFormat("ru-RU", {
  style: "currency", currency: "RUB", minimumFractionDigits: 2, maximumFractionDigits: 2,
});

function clearOutput() {
  result.hidden = true;
  empty.hidden = false;
  errorLabel.hidden = true;
  errorLabel.textContent = "";
}

function fillList(id, entries) {
  const rows = entries.map(([label, cents]) => {
    const row = document.createElement("div");
    const title = document.createElement("dt");
    const amount = document.createElement("dd");
    title.textContent = label;
    amount.textContent = rubles.format(cents / 100);
    row.append(title, amount);
    return row;
  });
  document.getElementById(id).replaceChildren(...rows);
}

function showResult(data) {
  document.querySelector("#total").textContent = rubles.format(data.total / 100);
  fillList("items", data.items);
  fillList("comparison", data.comparison);
  empty.hidden = true;
  result.hidden = false;
}

form.addEventListener("reset", clearOutput);
form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (buttons[0].disabled) return;

  clearOutput();
  const data = Object.fromEntries(new FormData(form));
  buttons.forEach((button) => { button.disabled = true; });
  try {
    const response = await fetch("/api/calculate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    const output = await response.json();
    if (response.ok) {
      showResult(output);
    } else {
      errorLabel.textContent = output.error;
      errorLabel.hidden = false;
    }
  } catch {
    errorLabel.textContent = "Не удалось выполнить расчёт. Проверьте запуск приложения.";
    errorLabel.hidden = false;
  } finally {
    buttons.forEach((button) => { button.disabled = false; });
  }
});

