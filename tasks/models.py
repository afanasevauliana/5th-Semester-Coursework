from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

class Task(models.Model):
    title = models.CharField(max_length=250)
    is_completed = models.BooleanField(default=False)
    planned_date = models.DateField()
    auto_reschedule = models.BooleanField(default=False)
    duration_minutes = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(360)],
    )
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
