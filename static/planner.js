const taskList = document.querySelector(".task-list");
const deleteDialog = document.querySelector("#delete-task-dialog");

document.addEventListener("click", (event) => {
  for (const actions of taskList.querySelectorAll(".task-actions[open]")) {
    if (!actions.contains(event.target)) {
      actions.open = false;
    }
  }
});

taskList.addEventListener("keydown", (event) => {
  const actions = event.target.closest(".task-actions[open]");
  if (event.key === "Escape" && actions) {
    actions.open = false;
    actions.querySelector("summary").focus();
  }
});

taskList.addEventListener("click", (event) => {
  const action = event.target.closest("button[type='button']");
  if (!action) return;

  const row = action.closest(".task-row");
  const actions = row.querySelector(".task-actions");
  const summary = actions.querySelector("summary");
  const title = row.querySelector(".task-title").textContent;
  const editForm = row.querySelector(".task-edit");
  const titleInput = editForm.querySelector("[name='new_title'], [name$='-title']");
  actions.open = false;

  if (action.hasAttribute("data-edit")) {
    row.setAttribute("data-editing", "");
    titleInput.focus();
    titleInput.select();
  } else if (action.hasAttribute("data-cancel-edit")) {
    row.removeAttribute("data-editing");
    titleInput.value = title;
    const durationInput = editForm.querySelector("[name='duration_minutes'], [name$='-duration_minutes']");
    durationInput.value = durationInput.dataset.originalValue ?? editForm.dataset.originalDuration;
    const rescheduleInput = editForm.querySelector("[name='auto_reschedule']");
    if (rescheduleInput) {
      rescheduleInput.checked = rescheduleInput.dataset.originalChecked === "true";
    }
    const dateInput = editForm.querySelector("input[type='date']");
    if (dateInput) dateInput.value = "";
    for (const invalidInput of editForm.querySelectorAll("[aria-invalid]")) {
      invalidInput.removeAttribute("aria-invalid");
      invalidInput.removeAttribute("aria-describedby");
    }
    row.querySelector(".form-error")?.remove();
    summary.focus();
  } else if (action.hasAttribute("data-confirm-delete")) {
    deleteDialog.querySelector("#delete-task-title").textContent = title;
    deleteDialog.querySelector("[name='task_id']").value =
      row.querySelector("[name='task_id']").value;
    summary.focus();
    deleteDialog.showModal();
  }
});
