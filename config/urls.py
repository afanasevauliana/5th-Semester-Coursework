from calendar import Calendar, monthrange
from datetime import date, timedelta
from django import forms
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.views import LoginView, LogoutView
from django.db.models import Count, Q
from django.db.models.functions import ExtractMonth
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import redirect, render
from django.urls import path
from django.views.decorators.http import require_POST
from tasks.models import Task

task_duration_field = forms.IntegerField(
    required=False,
    min_value=1,
    max_value=360,
    error_messages={
        "invalid": "Введи целое число минут.",
        "min_value": "Введи время от 1 до 360 минут.",
        "max_value": "Введи время от 1 до 360 минут.",
    },
)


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
def timer(request):
    timed_tasks = Task.objects.filter(
        owner=request.user,
        is_completed=False,
        duration_minutes__isnull=False,
    ).order_by("planned_date", "id")
    return render(request, "timer.html", {
        "timed_tasks": timed_tasks,
        "timer_user_id": request.user.pk,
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

    return render(request, "statistics.html", {
        "year": year,
        "previous_year": year - 1 if year > 1 else None,
        "next_year": year + 1 if year < date.max.year else None,
        "selected": months[selected_month.month - 1],
        "months": months,
    })


@login_required
@require_POST
def complete_timed_task(request):
    task_id = request.POST.get("task_id", "")
    if not (task_id.isascii() and task_id.isdecimal() and len(task_id) <= 19):
        return HttpResponseBadRequest()

    Task.objects.filter(
        pk=int(task_id),
        owner=request.user,
        is_completed=False,
        duration_minutes__isnull=False,
    ).update(is_completed=True)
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
    path("timer/", timer, name="timer"),
    path("statistics/", statistics, name="statistics"),
    path("timer/complete/", complete_timed_task, name="complete_timed_task"),
    path("register/", register, name="register"),
    path("login/", LoginView.as_view(template_name="login.html"), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
]
