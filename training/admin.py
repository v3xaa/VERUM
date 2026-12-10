from django.contrib import admin

from .models import TrainingAnswer, TrainingAttempt, TrainingEmail


@admin.register(TrainingEmail)
class TrainingEmailAdmin(admin.ModelAdmin):
    list_display = ("subject", "sender_address", "is_phishing")
    list_filter = ("is_phishing",)
    search_fields = ("subject", "sender_name", "sender_address", "body")


class TrainingAnswerInline(admin.TabularInline):
    model = TrainingAnswer
    extra = 0
    readonly_fields = ("answered_at",)


@admin.register(TrainingAttempt)
class TrainingAttemptAdmin(admin.ModelAdmin):
    list_display = ("user", "started_at", "finished_at", "total", "correct")
    list_filter = ("finished_at",)
    inlines = [TrainingAnswerInline]
