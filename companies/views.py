from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import IsCompanyAdmin
from .serializers import EmployeeSerializer, GenerateDemoSerializer
from .services import generate_demo_employees


class EmployeeQueryset:
    permission_classes = (IsCompanyAdmin,)
    serializer_class = EmployeeSerializer

    def get_queryset(self):
        return User.objects.filter(company=self.request.user.company, role="employee").order_by("id")


class EmployeeListView(EmployeeQueryset, generics.ListCreateAPIView):
    pass


class EmployeeDetailView(EmployeeQueryset, generics.RetrieveUpdateDestroyAPIView):
    http_method_names = ("get", "patch", "delete", "head", "options")


class GenerateDemoView(APIView):
    permission_classes = (IsCompanyAdmin,)

    def post(self, request):
        serializer = GenerateDemoSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        employees = generate_demo_employees(request.user.company, serializer.validated_data["count"])
        return Response(EmployeeSerializer(employees, many=True).data, status=status.HTTP_201_CREATED)
