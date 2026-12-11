from calendar import Calendar, monthrange
from datetime import date, timedelta
from django import forms
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.views import LoginView, LogoutView
from django.db import transaction
from django.db.models import Count, F, Q, Sum
from django.db.models.functions import ExtractMonth
from django.http import HttpResponse, HttpResponseBadRequest, JsonResponse
from django.shortcuts import redirect, render
from django.urls import path
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST
from tasks.models import FocusSession, Task

task_duration_field = forms.IntegerField(
    label="Время на выполнение, мин",
    required=False,
    min_value=1,
    max_value=360,
    error_messages={
        "invalid": "Введи целое число минут.",
        "min_value": "Введи время от 1 до 360 минут.",
        "max_value": "Введи время от 1 до 360 минут.",
    },
)


class TaskQueueForm(forms.Form):
    title = forms.CharField(label="Задача", max_length=250)
    duration_minutes = task_duration_field


class TaskQueueEditForm(TaskQueueForm):
    planned_date = forms.DateField(
        label="Дата в календаре",
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}),
    )


class FocusSessionForm(forms.Form):
    session_id = forms.UUIDField()
    duration_minutes = forms.IntegerField(min_value=0, max_value=360)
    completed_at = forms.DateTimeField()


def reschedule_overdue_tasks(user, today):
    Task.objects.filter(
        owner=user,
        auto_reschedule=True,
        is_completed=False,
        planned_date__lt=today,
    ).update(planned_date=today)


@login_required
def task_list(request):
    today = date.today()
    date_from_url = request.GET.get("date", today.isoformat())
    try:
        selected_date = date.fromisoformat(date_from_url)
    except ValueError:
        selected_date = today

    month_start = selected_date.replace(day=1)
    month_from_url = request.GET.get("month")
    if month_from_url:
        try:
            month_start = date.fromisoformat(f"{month_from_url}-01")
        except ValueError:
            pass

    weeks = [
        [month_start.replace(day=day) if day else None for day in week]
        for week in Calendar().monthdayscalendar(month_start.year, month_start.month)
    ]

    previous_month = None
    if month_start > date.min:
        previous_month = (month_start - timedelta(days=1)).replace(day=1)

    next_month = None
    if month_start < date.max.replace(day=1):
        days_in_month = monthrange(month_start.year, month_start.month)[1]
        next_month = month_start + timedelta(days=days_in_month)

    title = ""
    error = ""
    edit_task_id = ""
    edit_error = ""
    edit_title = ""
    duration_input = ""
    edit_duration_minutes = ""
    auto_reschedule = False
    edit_auto_reschedule = False

    if request.method == "POST":
        day_url = f"/?month={month_start.isoformat()[:7]}&date={selected_date.isoformat()}"
        if request.POST.get("action") == "delete":
            task_id = request.POST.get("task_id", "")
            if task_id.isascii() and task_id.isdecimal() and len(task_id) <= 19:
                Task.objects.filter(
                    pk=int(task_id),
                    owner=request.user,
                    planned_date=selected_date,
                ).delete()
            return redirect(day_url)

        if request.POST.get("action") == "set_completed":
            task_id = request.POST.get("task_id", "")
            is_completed = request.POST.get("is_completed")
            if task_id.isascii() and task_id.isdecimal() and len(task_id) <= 19 and is_completed in {"0", "1"}:
                Task.objects.filter(
                    pk=int(task_id),
                    owner=request.user,
                    planned_date=selected_date,
                ).update(is_completed=is_completed == "1")
            return redirect(day_url)

        submitted_duration = request.POST.get("duration_minutes", "")
        submitted_auto_reschedule = request.POST.get("auto_reschedule") == "1"
        duration_error = ""
        try:
            duration_minutes = task_duration_field.clean(submitted_duration)
        except forms.ValidationError as exc:
            duration_error = exc.messages[0]

        if request.POST.get("action") == "edit":
            task_id = request.POST.get("task_id", "")
            new_title = request.POST.get("new_title", "").strip()
            if not (task_id.isascii() and task_id.isdecimal() and len(task_id) <= 19):
                return redirect(day_url)

            if not 1 <= len(new_title) <= 250 or duration_error:
                edit_task_id = task_id
                edit_error = (
                    "Введи название задачи от 1 до 250 символов."
                    if not 1 <= len(new_title) <= 250 else duration_error
                )
                edit_title = new_title
                edit_duration_minutes = submitted_duration
                edit_auto_reschedule = submitted_auto_reschedule
            else:
                Task.objects.filter(
                    pk=int(task_id),
                    owner=request.user,
                    planned_date=selected_date,
                ).update(
                    title=new_title,
                    duration_minutes=duration_minutes,
                    auto_reschedule=submitted_auto_reschedule,
                )
                return redirect(day_url)
        else:
            title = request.POST.get("title", "").strip()
            duration_input = submitted_duration
            auto_reschedule = submitted_auto_reschedule
            if not title or len(title) > 250:
                error = "Введи название задачи от 1 до 250 символов."
            elif duration_error:
                error = duration_error
            else:
                Task.objects.create(
                    title=title,
                    planned_date=selected_date,
                    duration_minutes=duration_minutes,
                    auto_reschedule=auto_reschedule,
                    owner=request.user,
                )
                return redirect(day_url)

    if request.method == "GET":
        reschedule_overdue_tasks(request.user, today)

    tasks = Task.objects.filter(owner=request.user, planned_date=selected_date,).order_by("id")
    month_end = month_start.replace(
        day=monthrange(month_start.year, month_start.month)[1]
    )
    days_with_tasks = {
        row["planned_date"]: row["unfinished"]
        for row in Task.objects.filter(
            owner=request.user,
            planned_date__range=(month_start, month_end),
        )
        .values("planned_date")
        .annotate(unfinished=Count("pk", filter=Q(is_completed=False)))
    }
    days_with_unfinished_tasks = {
        day for day, unfinished in days_with_tasks.items() if unfinished > 0
    }
    return render(request, "index.html", {
        "username": request.user.get_username(),
        "timer_user_id": request.user.pk,
        "month_start": month_start,
        "previous_month": previous_month,
        "next_month": next_month,
        "weeks": weeks,
        "days_with_tasks": days_with_tasks,
        "days_with_unfinished_tasks": days_with_unfinished_tasks,
        "selected_date": selected_date,
        "tasks": tasks,
        "title": title,
        "duration_input": duration_input,
        "auto_reschedule": auto_reschedule,
        "error": error,
        "edit_task_id": edit_task_id,
        "edit_error": edit_error,
        "edit_title": edit_title,
        "edit_duration_minutes": edit_duration_minutes,
        "edit_auto_reschedule": edit_auto_reschedule,
        })

@login_required
def task_queue(request):
    tasks = Task.objects.filter(owner=request.user, planned_date__isnull=True)
    create_form = TaskQueueForm()
    edit_form = None
    edit_task_id = None

    if request.method == "POST":
        action = request.POST.get("action")
        if action == "create":
            create_form = TaskQueueForm(request.POST)
            if create_form.is_valid():
                tasks.create(owner=request.user, **create_form.cleaned_data)
                return redirect("task_queue")
        elif action in {"edit", "set_completed", "delete"}:
            task_id = request.POST.get("task_id", "")
            if not (task_id.isascii() and task_id.isdecimal() and len(task_id) <= 19):
                return HttpResponseBadRequest()
            matching_task = tasks.filter(pk=int(task_id))
            if action == "delete":
                matching_task.delete()
                return redirect("task_queue")
            if action == "set_completed":
                completed = request.POST.get("is_completed")
                if completed not in {"0", "1"}:
                    return HttpResponseBadRequest()
                matching_task.update(is_completed=completed == "1")
                return redirect("task_queue")

            task = matching_task.first()
            if task is None:
                return redirect("task_queue")
            edit_task_id = task.pk
            edit_form = TaskQueueEditForm(request.POST, prefix=f"task-{task.pk}")
            if edit_form.is_valid():
                matching_task.update(**edit_form.cleaned_data)
                return redirect("task_queue")
        else:
            return HttpResponseBadRequest()

    rows = [
        (task, edit_form if task.pk == edit_task_id else TaskQueueEditForm(
            prefix=f"task-{task.pk}",
            initial={"title": task.title, "duration_minutes": task.duration_minutes},
        ))
        for task in tasks.order_by("is_completed", "pk")
    ]
    return render(request, "task-list.html", {
        "create_form": create_form,
        "rows": rows,
        "timer_user_id": request.user.pk,
    })


@login_required
def timer(request):
    return render(request, "timer.html", {
        "timed_tasks": timed_tasks_for(request.user).order_by("planned_date", "id"),
        "selected_task_id": request.GET.get("task", ""),
        "timer_user_id": request.user.pk,
    })


def timed_tasks_for(user):
    return Task.objects.filter(
        owner=user,
        is_completed=False,
        duration_minutes__isnull=False,
    )


@login_required
@require_GET
@never_cache
def timer_suggestions(request):
    try:
        minutes = task_duration_field.clean(request.GET.get("minutes"))
    except forms.ValidationError:
        return HttpResponseBadRequest()
    if minutes is None:
        return HttpResponseBadRequest()

    remaining = minutes
    suggestions = []
    candidates = timed_tasks_for(request.user).filter(duration_minutes__range=(1, minutes))
    candidates = candidates.order_by(F("planned_date").asc(nulls_last=True), "pk")
    for task_id, title, duration in candidates.values_list("pk", "title", "duration_minutes").iterator():
        if duration > remaining:
            continue
        suggestions.append({"id": str(task_id), "title": title, "minutes": duration})
        remaining -= duration
        if remaining == 0:
            break

    return JsonResponse({
        "tasks": suggestions,
        "total_minutes": minutes - remaining,
        "remaining_minutes": remaining,
    })


@login_required
def statistics(request):
    today = date.today()
    if request.method == "GET":
        reschedule_overdue_tasks(request.user, today)
    try:
        year = int(request.GET.get("year", today.year))
        month = int(request.GET.get("month", today.month))
        selected_month = date(year, month, 1)
    except ValueError:
        selected_month = today.replace(day=1)

    year = selected_month.year
    counts = {
        row["month"]: row
        for row in Task.objects.filter(
            owner=request.user,
            planned_date__range=(date(year, 1, 1), date(year, 12, 31)),
        )
        .annotate(month=ExtractMonth("planned_date"))
        .values("month")
        .annotate(total=Count("pk"), completed=Count("pk", filter=Q(is_completed=True)))
    }

    max_total = max((row["total"] for row in counts.values()), default=1)
    months = []
    for number in range(1, 13):
        counts_for_month = counts.get(number, {})
        total = counts_for_month.get("total", 0)
        completed = counts_for_month.get("completed", 0)
        months.append({
            "date": date(year, number, 1),
            "number": number,
            "total": total,
            "completed": completed,
            "remaining": total - completed,
            "percent": completed * 100 / total if total else 0,
            "height": total * 100 / max_total,
        })

    focus_sessions = FocusSession.objects.filter(owner=request.user)
    focus_today = timezone.localdate()
    week_start = focus_today - timedelta(days=focus_today.weekday())
    week_minutes = focus_sessions.filter(
        completed_at__date__range=(week_start, week_start + timedelta(days=6)),
    ).aggregate(minutes=Sum("duration_minutes", default=0))["minutes"]
    week_hours, week_remaining_minutes = divmod(week_minutes, 60)

    return render(request, "statistics.html", {
        "year": year,
        "previous_year": year - 1 if year > 1 else None,
        "next_year": year + 1 if year < date.max.year else None,
        "selected": months[selected_month.month - 1],
        "months": months,
        "timer_user_id": request.user.pk,
        "focus_sessions": focus_sessions.order_by("-completed_at", "-pk")[:10],
        "focus_week_hours": week_hours,
        "focus_week_minutes": week_remaining_minutes,
    })


@login_required
@require_POST
def complete_timed_task(request):
    task_id = request.POST.get("task_id", "")
    if task_id and not (task_id.isascii() and task_id.isdecimal() and len(task_id) <= 19):
        return HttpResponseBadRequest()

    tasks = Task.objects.filter(owner=request.user, pk=int(task_id) if task_id else None)
    if "session_id" not in request.POST:
        if not task_id:
            return HttpResponseBadRequest()
        tasks.filter(is_completed=False, duration_minutes__isnull=False).update(is_completed=True)
        return HttpResponse(status=204)

    form = FocusSessionForm(request.POST)
    if not form.is_valid():
        return HttpResponseBadRequest()
    data = form.cleaned_data
    with transaction.atomic():
        task = tasks.first()
        _, created = FocusSession.objects.get_or_create(
            owner=request.user,
            session_id=data["session_id"],
            defaults={
                "task": task,
                "task_title": task.title if task else "",
                "duration_minutes": data["duration_minutes"],
                "completed_at": min(data["completed_at"], timezone.now()),
            },
        )
        if created and task and not task.is_completed:
            tasks.update(is_completed=True)
    return HttpResponse(status=204)


def register(request):
    form = UserCreationForm(request.POST if request.method == "POST" else None)
    form.fields["username"].label = "Логин"

    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("login")

    return render(request, "register.html", {"form": form})


urlpatterns = [
    path("", task_list, name="task_list"),
    path("list/", task_queue, name="task_queue"),
    path("timer/", timer, name="timer"),
    path("timer/suggestions/", timer_suggestions, name="timer_suggestions"),
    path("statistics/", statistics, name="statistics"),
    path("timer/complete/", complete_timed_task, name="complete_timed_task"),
    path("register/", register, name="register"),
    path("login/", LoginView.as_view(template_name="login.html"), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
]
