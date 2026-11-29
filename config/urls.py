from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.views import LoginView, LogoutView
from django.shortcuts import redirect, render
from django.urls import path


@login_required
def task_list(request):
    return render(request, "index.html", {"username": request.user.get_username()})


def register(request):
    form = UserCreationForm(request.POST if request.method == "POST" else None)
    form.fields["username"].label = "Логин"

    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("login")

    return render(request, "register.html", {"form": form})


urlpatterns = [
    path("", task_list, name="task_list"),
    path("register/", register, name="register"),
    path("login/", LoginView.as_view(template_name="login.html"), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
]
