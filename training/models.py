from django.conf import settings
from django.db import models


class TrainingEmail(models.Model):
    sender_name = models.CharField(max_length=100)
    sender_address = models.CharField(max_length=150)
    subject = models.CharField(max_length=200)
    body = models.TextField()
    link_label = models.CharField(max_length=150, blank=True)
    link_display_url = models.CharField(max_length=300, blank=True)
    is_phishing = models.BooleanField()
    explanation = models.TextField()

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.subject


class TrainingAttempt(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="training_attempts",
    )
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    total = models.PositiveSmallIntegerField(default=0)
    correct = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["-started_at", "-id"]

    def __str__(self):
        return f"attempt {self.pk}"


class TrainingAnswer(models.Model):
    attempt = models.ForeignKey(
        TrainingAttempt,
        on_delete=models.CASCADE,
        related_name="answers",
    )
    email = models.ForeignKey(TrainingEmail, on_delete=models.CASCADE)
    chosen_is_phishing = models.BooleanField()
    is_correct = models.BooleanField()
    answered_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("attempt", "email")]
        ordering = ["answered_at", "id"]

    def __str__(self):
        return f"{self.attempt_id}:{self.email_id}"
