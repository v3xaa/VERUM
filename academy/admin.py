from django.contrib import admin

from .models import Article, Question, Quiz


class QuestionInline(admin.TabularInline):
    model = Question
    extra = 0


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    list_display = ("title", "slug", "is_published", "created_at")
    list_filter = ("is_published",)
    search_fields = ("title", "summary", "body")
    prepopulated_fields = {"slug": ("title",)}


@admin.register(Quiz)
class QuizAdmin(admin.ModelAdmin):
    list_display = ("title", "article")
    inlines = [QuestionInline]
