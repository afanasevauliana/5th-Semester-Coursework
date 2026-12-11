const timerStorageKey = `study-planner.timer.${document.querySelector("#timer-completion").dataset.userId}`;
const pendingTimerPrefix = `${timerStorageKey}.pending.`;
const pendingTimers = new Map();

function rememberExpiredSession() {
  try {
    const session = JSON.parse(localStorage.getItem(timerStorageKey));
    if (!session || session.completionSent || !Number.isSafeInteger(session.endTime) ||
        session.endTime <= 0 || session.endTime > Date.now() ||
        (!session.sessionId && !session.taskId)) return;

    const key = pendingTimerPrefix + (session.sessionId ?? `${session.taskId}-${session.endTime}`);
    if (pendingTimers.has(key)) return;
    pendingTimers.set(key, session);
    localStorage.setItem(key, JSON.stringify(session));
  } catch {
    // Keep an already queued completion in memory if storage is unavailable.
  }
}

{
  const form = document.querySelector("#timer-completion");
  let saving = false;

  function showCompletedTask(taskId) {
    const taskSelect = document.querySelector("#timer-task");
    const option = taskSelect && Array.from(taskSelect.options).find(
      (item) => item.value === taskId,
    );
    if (option) {
      option.remove();
      taskSelect.dispatchEvent(new CustomEvent("timed-task-completed", {detail: taskId}));
    }

    const completionForm = Array.from(document.querySelectorAll(".task-completion-form")).find(
      (item) => item.elements.task_id.value === taskId,
    );
    if (completionForm) {
      completionForm.elements.is_completed.value = "0";
      const button = completionForm.querySelector(".task-check");
      button.setAttribute("aria-pressed", "true");
      button.firstElementChild.textContent = "✓";
      const row = completionForm.closest(".task-row");
      row.querySelector(".task-title").classList.add("task-completed");
      row.querySelector("[data-task-timer]")?.remove();
    }
  }

  async function completeExpiredSessions() {
    rememberExpiredSession();
    if (saving) return;

    try {
      for (const key of Object.keys(localStorage)) {
        if (!key.startsWith(pendingTimerPrefix)) continue;
        const session = JSON.parse(localStorage.getItem(key));
        if (session) pendingTimers.set(key, session);
      }
    } catch {
      // Completions already in memory can still be sent.
    }

    if (!pendingTimers.size) return;
    saving = true;
    let historyChanged = false;
    try {
      for (const [key, session] of [...pendingTimers]) {
        const data = new FormData(form);
        data.set("task_id", session.taskId);
        if (session.sessionId) {
          data.set("session_id", session.sessionId);
          data.set("duration_minutes", session.durationMinutes);
          data.set("completed_at", new Date(session.endTime).toISOString());
        }
        const response = await fetch(form.action, {method: "POST", body: data});
        if (response.status !== 204) continue;

        pendingTimers.delete(key);
        localStorage.removeItem(key);
        const current = JSON.parse(localStorage.getItem(timerStorageKey));
        if (current?.endTime === session.endTime && current.taskId === session.taskId &&
            current.sessionId === session.sessionId) {
          current.completionSent = true;
          localStorage.setItem(timerStorageKey, JSON.stringify(current));
        }
        if (session.taskId) showCompletedTask(session.taskId);
        if (session.sessionId) historyChanged = true;
      }
    } catch {
      // Retry an expired session when the server is reachable again.
    } finally {
      saving = false;
      if (historyChanged && document.querySelector("#focus-history")) window.location.reload();
    }
  }

  completeExpiredSessions();
  setInterval(completeExpiredSessions, 1000);
  window.addEventListener("pageshow", completeExpiredSessions);
  document.addEventListener("timer-expired", completeExpiredSessions);
}
