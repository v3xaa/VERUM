from django.urls import path
from accounts.pages import PartATemplateView

from .views import CampaignDetailView, CampaignListView, CampaignSendView, TemplateListView, demo_action

urlpatterns = [
    path("api/templates/", TemplateListView.as_view()),
    path("api/campaigns/", CampaignListView.as_view()),
    path("api/campaigns/<int:pk>/", CampaignDetailView.as_view()),
    path("api/campaigns/<int:pk>/send/", CampaignSendView.as_view()),
    path("t/<uuid:token>/", demo_action, {"action": "clicked"}, name="part-a-demo-click"),
    path("r/<uuid:token>/", demo_action, {"action": "reported"}, name="part-a-demo-report"),
    path("campaigns/", PartATemplateView.as_view(template_name="a/campaigns.html")),
    path("campaigns/new/", PartATemplateView.as_view(template_name="a/campaign_new.html")),
    path("campaigns/<int:pk>/", PartATemplateView.as_view(template_name="a/campaign_detail.html")),
]
