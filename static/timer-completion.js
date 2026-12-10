const timerStorageKey = `study-planner.timer.${document.querySelector("#timer-completion").dataset.userId}`;

{
  const form = document.querySelector("#timer-completion");
  let saving = false;

  function showCompletedTask(taskId) {
    const taskSelect = document.querySelector("#timer-task");
    const option = taskSelect && Array.from(taskSelect.options).find(
      (item) => item.value === taskId,
    );
    if (option) option.remove();

    const completionForm = Array.from(document.querySelectorAll(".task-completion-form")).find(
      (item) => item.elements.task_id.value === taskId,
    );
    if (completionForm) {
      completionForm.elements.is_completed.value = "0";
      const button = completionForm.querySelector(".task-check");
      button.setAttribute("aria-pressed", "true");
      button.firstElementChild.textContent = "✓";
      completionForm.closest(".task-row").querySelector(".task-title")
        .classList.add("task-completed");
    }
  }

  async function completeExpiredTask() {
    if (saving) return;

    let savedSession;
    let session;
    try {
      savedSession = localStorage.getItem(timerStorageKey);
      session = JSON.parse(savedSession);
    } catch {
      return;
    }

    if (!session?.taskId || session.completionSent || !Number.isFinite(session.endTime) ||
        session.endTime <= 0 || session.endTime > Date.now()) return;

    saving = true;
    try {
      const data = new FormData(form);
      data.set("task_id", session.taskId);
      const response = await fetch(form.action, {method: "POST", body: data});
      if (response.status !== 204) return;

      showCompletedTask(session.taskId);
      if (localStorage.getItem(timerStorageKey) === savedSession) {
        session.completionSent = true;
        localStorage.setItem(timerStorageKey, JSON.stringify(session));
      }
    } catch {
      // Retry an expired session when the server is reachable again.
    } finally {
      saving = false;
    }
  }

  completeExpiredTask();
  setInterval(completeExpiredTask, 1000);
  window.addEventListener("pageshow", completeExpiredTask);
  document.addEventListener("timer-expired", completeExpiredTask);
}
