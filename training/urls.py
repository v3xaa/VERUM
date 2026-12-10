from django.urls import path

from . import api, views


urlpatterns = [
    path("training/", views.training, name="training"),
    path("my-results/", views.my_results, name="my-results"),
    path("api/training/attempts/", api.AttemptListCreate.as_view(), name="api-attempts"),
    path(
        "api/training/attempts/<int:attempt_id>/answers/",
        api.AttemptAnswers.as_view(),
        name="api-attempt-answers",
    ),
    path("api/training/me/", api.MeView.as_view(), name="api-training-me"),
]
