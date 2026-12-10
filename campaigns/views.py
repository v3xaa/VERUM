from django.http import HttpResponseNotAllowed
from django.shortcuts import render
from rest_framework import generics
from rest_framework.response import Response

from accounts.pages import part_a_base
from accounts.permissions import IsCompanyAdmin
from .models import Campaign, EmailTemplate
from .serializers import CampaignDetailSerializer, CampaignSerializer, TemplateSerializer
from .services import record_demo_action, send_demo


class TemplateListView(generics.ListAPIView):
    permission_classes = (IsCompanyAdmin,)
    serializer_class = TemplateSerializer
    queryset = EmailTemplate.objects.filter(is_active=True).order_by("id")


class CompanyCampaigns:
    permission_classes = (IsCompanyAdmin,)

    def get_queryset(self):
        return Campaign.objects.filter(company=self.request.user.company).order_by("-id")


class CampaignListView(CompanyCampaigns, generics.ListCreateAPIView):
    serializer_class = CampaignSerializer


class CampaignDetailView(CompanyCampaigns, generics.RetrieveAPIView):
    serializer_class = CampaignDetailSerializer

    def get_queryset(self):
        return super().get_queryset().prefetch_related("targets__user")


class CampaignSendView(CompanyCampaigns, generics.GenericAPIView):
    serializer_class = CampaignDetailSerializer

    def post(self, request, pk):
        campaign = self.get_object()
        send_demo(campaign)
        return Response(self.get_serializer(campaign).data)


def demo_action(request, token, action):
    if request.method != "GET":
        return HttpResponseNotAllowed(["GET"])
    target = record_demo_action(token, action)
    response = render(request, "a/demo_action.html", {
        "part_a_base": part_a_base(),
        "action": action,
        "status": target.status,
        "red_flags": target.campaign.template.red_flags.splitlines(),
    })
    response["Cache-Control"] = "no-store"
    response["Referrer-Policy"] = "no-referrer"
    return response
