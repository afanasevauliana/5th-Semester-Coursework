from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

class Task(models.Model):
    title = models.CharField(max_length=250)
    is_completed = models.BooleanField(default=False)
    planned_date = models.DateField(null=True, blank=True)
    auto_reschedule = models.BooleanField(default=False)
    duration_minutes = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(360)],
    )
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)


class FocusSession(models.Model):
    id = models.BigAutoField(primary_key=True)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    session_id = models.UUIDField()
    task = models.ForeignKey(Task, null=True, blank=True, on_delete=models.SET_NULL)
    task_title = models.CharField(max_length=250, blank=True)
    duration_minutes = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(0), MaxValueValidator(360)],
    )
    completed_at = models.DateTimeField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["owner", "session_id"], name="unique_owner_focus_session"),
        ]
        indexes = [models.Index(fields=["owner", "-completed_at"])]
