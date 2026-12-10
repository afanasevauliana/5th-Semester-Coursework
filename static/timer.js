const display = document.querySelector("#timer-display");
const startButton = document.querySelector("#timer-start");
const pauseButton = document.querySelector("#timer-pause");
const resetButton = document.querySelector("#timer-reset");
const taskSelect = document.querySelector("#timer-task");

let sessionStarted = false;
let remainingTime = selectedDuration();
let endTime = 0;
let intervalId = null;

function selectedDuration() {
  return Number(taskSelect.selectedOptions[0].dataset.minutes) * 60 * 1000;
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
}

function stopTicking() {
  clearInterval(intervalId);
  intervalId = null;
}

function saveSession() {
  const session = {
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
  if (!taskAvailable && !expired) return;

  stopTicking();
  taskSelect.value = taskAvailable ? session.taskId : "";
  sessionStarted = true;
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

startButton.addEventListener("click", () => {
  if (!sessionStarted) {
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
  stopTicking();
  sessionStarted = false;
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

window.addEventListener("pageshow", (event) => {
  if (event.persisted) {
    restoreSession();
    render();
  }
});

restoreSession();
render();
