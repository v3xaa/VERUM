from django.urls import path

from . import api, views


urlpatterns = [
    path("", views.home, name="home"),
    path("academy/", views.academy, name="academy"),
    path("academy/<slug:slug>/", views.article, name="article"),
    path("quizzes/", views.quizzes, name="quizzes"),
    path("quizzes/<int:quiz_id>/", views.quiz, name="quiz"),
    path("api/academy/articles/", api.ArticleList.as_view(), name="api-articles"),
    path(
        "api/academy/articles/<slug:slug>/",
        api.ArticleDetail.as_view(),
        name="api-article",
    ),
    path("api/academy/quizzes/", api.QuizList.as_view(), name="api-quizzes"),
    path(
        "api/academy/quizzes/<int:quiz_id>/",
        api.QuizDetail.as_view(),
        name="api-quiz",
    ),
    path(
        "api/academy/quizzes/<int:quiz_id>/submit/",
        api.QuizSubmit.as_view(),
        name="api-quiz-submit",
    ),
]
