const display = document.querySelector("#timer-display");
const startButton = document.querySelector("#timer-start");
const pauseButton = document.querySelector("#timer-pause");
const resetButton = document.querySelector("#timer-reset");
const taskSelect = document.querySelector("#timer-task");
const taskFromLink = taskSelect.value;
const minuteSlider = document.querySelector("#timer-minutes");
const minuteValue = document.querySelector("#timer-minute-value");
const minuteDown = document.querySelector("#timer-minute-down");
const minuteUp = document.querySelector("#timer-minute-up");
const suggestButton = document.querySelector("#timer-suggest");
const suggestionStatus = document.querySelector("#timer-suggestion-status");
const suggestionChoices = document.querySelector("#timer-suggestion-choices");
const suggestionList = document.querySelector("#timer-suggestion-list");
const minMinutes = Number(minuteSlider.min);
const maxMinutes = Number(minuteSlider.max);
const freeMinutesStorageKey = `${timerStorageKey}.free-minutes`;
let freeMinutes = minuteSlider.valueAsNumber;
let suggestionRequest = null;

try {
  const savedMinutes = Number(localStorage.getItem(freeMinutesStorageKey));
  if (Number.isInteger(savedMinutes) && savedMinutes >= minMinutes && savedMinutes <= maxMinutes) {
    freeMinutes = savedMinutes;
  }
} catch {
  // The slider keeps its default when browser storage is unavailable.
}

let sessionStarted = false;
let sessionId;
let sessionMinutes;
let remainingTime = selectedDuration();
let endTime = 0;
let intervalId = null;
let activeSuggestionTask = null;

function selectedMinutes() {
  return taskSelect.value
    ? Number(taskSelect.selectedOptions[0].dataset.minutes)
    : freeMinutes;
}

function selectedDuration() {
  return selectedMinutes() * 60 * 1000;
}

function render() {
  const totalSeconds = Math.ceil(remainingTime / 1000);
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;

  display.textContent =
    `${String(minutes).padStart(2, "0")}:${String(seconds).padStart(2, "0")}`;

  startButton.disabled = intervalId !== null || remainingTime === 0;
  pauseButton.disabled = intervalId === null;
  taskSelect.disabled = sessionStarted && remainingTime > 0;
  const durationMinutes = selectedMinutes();
  minuteSlider.value = durationMinutes;
  minuteSlider.disabled = taskSelect.disabled || Boolean(taskSelect.value);
  suggestButton.disabled = minuteSlider.disabled || suggestionRequest !== null;
  const activeTask = taskSelect.disabled ? taskSelect.value : null;
  if (activeTask !== activeSuggestionTask) {
    activeSuggestionTask = activeTask;
    renderSuggestionButtons();
  }
  minuteDown.disabled = minuteSlider.disabled || freeMinutes <= minMinutes;
  minuteUp.disabled = minuteSlider.disabled || freeMinutes >= maxMinutes;
  const durationLabel = `${durationMinutes} мин`;
  if (minuteValue.value !== durationLabel) minuteValue.value = durationLabel;
}

function renderSuggestionButtons() {
  for (const button of suggestionList.querySelectorAll("button[data-task-id]:not([data-completion])")) {
    const isCurrent = button.dataset.taskId === activeSuggestionTask;
    button.textContent = isCurrent ? "Готово" : "Выбрать";
    button.disabled = activeSuggestionTask !== null && !isCurrent;
    const action = isCurrent ? "Завершить" : "Выбрать";
    button.setAttribute("aria-label", `${action} задачу «${button.dataset.taskTitle}»`);
  }
}

function stopTicking() {
  clearInterval(intervalId);
  intervalId = null;
}

function saveSession(durationMinutes = sessionMinutes) {
  const session = {
    sessionId,
    durationMinutes,
    taskId: taskSelect.value,
    remainingTime,
    endTime,
  };
  try {
    localStorage.setItem(timerStorageKey, JSON.stringify(session));
  } catch {
    // Keep the timer usable when the browser blocks storage.
  }
}

function restoreSession() {
  let session;
  try {
    session = JSON.parse(localStorage.getItem(timerStorageKey));
  } catch {
    return;
  }

  if (!session || !Number.isFinite(session.remainingTime) ||
      !Number.isFinite(session.endTime) || session.remainingTime < 0 ||
      session.endTime < 0) {
    return;
  }

  const taskAvailable = Array.from(taskSelect.options).some(
    (option) => option.value === session.taskId,
  );
  const expired = session.endTime > 0 && session.endTime <= Date.now();
  if (taskFromLink && expired && (session.completionSent || !session.taskId)) return;
  if (!taskAvailable && !expired) return;

  stopTicking();
  taskSelect.value = taskAvailable ? session.taskId : "";
  sessionStarted = true;
  sessionId = session.sessionId;
  sessionMinutes = session.durationMinutes;
  remainingTime = session.remainingTime;
  endTime = session.endTime;
  if (endTime > 0) {
    intervalId = setInterval(tick, 200);
    tick();
  }
}

function tick() {
  remainingTime = Math.max(0, endTime - Date.now());

  if (remainingTime === 0) {
    stopTicking();
    document.dispatchEvent(new Event("timer-expired"));
  }

  render();
}

function newSessionId() {
  return Array.from(crypto.getRandomValues(new Uint8Array(16)),
    (byte) => byte.toString(16).padStart(2, "0")).join("");
}

startButton.addEventListener("click", () => {
  if (!sessionStarted) {
    sessionId = newSessionId();
    sessionMinutes = selectedMinutes();
    remainingTime = selectedDuration();
  }

  sessionStarted = true;
  endTime = Date.now() + remainingTime;
  intervalId = setInterval(tick, 200);
  saveSession();
  tick();
});

pauseButton.addEventListener("click", () => {
  stopTicking();
  tick();
  if (remainingTime === 0) return;
  endTime = 0;
  saveSession();
});

function resetTimer() {
  rememberExpiredSession();
  stopTicking();
  sessionStarted = false;
  sessionId = undefined;
  sessionMinutes = undefined;
  endTime = 0;
  remainingTime = selectedDuration();
  try {
    localStorage.removeItem(timerStorageKey);
  } catch {
    // The timer can still reset on this page.
  }
  render();
}

resetButton.addEventListener("click", resetTimer);
taskSelect.addEventListener("change", resetTimer);
taskSelect.addEventListener("timed-task-completed", (event) => {
  const choice = suggestionList.querySelector(`[data-task-id="${event.detail}"]`);
  if (choice) {
    choice.dataset.completion = "saved";
    choice.disabled = true;
    choice.textContent = "Выполнено";
    choice.removeAttribute("aria-label");
  }
  render();
});

function showSuggestions({tasks, total_minutes, remaining_minutes}, budget) {
  suggestionStatus.textContent = tasks.length
    ? `${total_minutes} из ${budget} мин · осталось ${remaining_minutes} мин`
    : "Нет незавершённых задач, которые помещаются в это время.";
  for (const task of tasks) {
    const row = document.createElement("li");
    const description = document.createElement("div");
    const duration = document.createElement("span");
    duration.className = "task-duration";
    duration.textContent = `${task.minutes} мин`;
    description.append(task.title, duration);

    const choose = document.createElement("button");
    choose.type = "button";
    choose.dataset.taskId = task.id;
    choose.dataset.taskTitle = task.title;
    choose.addEventListener("click", () => {
      if (choose.disabled) return;
      if (taskSelect.disabled) {
        if (taskSelect.value !== task.id) return;
        const now = Date.now();
        if (!endTime || now < endTime) {
          choose.dataset.completion = "pending";
          choose.disabled = true;
          const timeLeft = endTime ? endTime - now : remainingTime;
          const plannedMinutes = sessionMinutes ?? selectedMinutes();
          const workedMinutes = Math.max(0, Math.floor(plannedMinutes - timeLeft / 60000));
          sessionId ??= newSessionId();
          endTime = now;
          remainingTime = 0;
          saveSession(workedMinutes);
        }
        tick();
        return;
      }
      const option = Array.from(taskSelect.options).find((item) => item.value === task.id)
        ?? taskSelect.appendChild(new Option("", task.id));
      option.textContent = `${task.title} · ${task.minutes} мин`;
      option.dataset.minutes = task.minutes;
      taskSelect.value = task.id;
      resetTimer();
      startButton.focus();
    });
    row.append(description, choose);
    suggestionList.append(row);
  }
  suggestionChoices.hidden = tasks.length === 0;
  renderSuggestionButtons();
}

suggestButton.addEventListener("click", async () => {
  if (suggestButton.disabled) return;
  const request = new AbortController();
  suggestionRequest = request;
  const budget = freeMinutes;
  suggestionList.replaceChildren();
  suggestionChoices.hidden = true;
  suggestionStatus.textContent = "Подбираем задачи…";
  render();

  try {
    const url = new URL(suggestButton.dataset.url, window.location.href);
    url.searchParams.set("minutes", budget);
    const response = await fetch(url, {signal: request.signal});
    if (!response.ok) throw new Error("Suggestions request failed");
    const result = await response.json();
    if (suggestionRequest === request) showSuggestions(result, budget);
  } catch {
    if (suggestionRequest === request) {
      suggestionStatus.textContent = "Не удалось подобрать задачи. Попробуй ещё раз.";
    }
  } finally {
    if (suggestionRequest === request) {
      suggestionRequest = null;
      render();
    }
  }
});

function setFreeMinutes(minutes) {
  if (minuteSlider.disabled || taskSelect.value) return;
  const nextMinutes = Math.max(minMinutes, Math.min(maxMinutes, minutes));
  if (nextMinutes === freeMinutes) return;
  freeMinutes = nextMinutes;
  suggestionRequest?.abort();
  suggestionRequest = null;
  suggestionList.replaceChildren();
  suggestionChoices.hidden = true;
  suggestionStatus.textContent = "";
  try {
    localStorage.setItem(freeMinutesStorageKey, freeMinutes);
  } catch {
    // The chosen duration is still available on this page.
  }
  resetTimer();
}

minuteSlider.addEventListener("input", () => setFreeMinutes(minuteSlider.valueAsNumber));
minuteDown.addEventListener("click", () => setFreeMinutes(minuteSlider.valueAsNumber - 1));
minuteUp.addEventListener("click", () => setFreeMinutes(minuteSlider.valueAsNumber + 1));

window.addEventListener("pageshow", (event) => {
  if (event.persisted) {
    restoreSession();
    render();
  }
});

restoreSession();
render();
