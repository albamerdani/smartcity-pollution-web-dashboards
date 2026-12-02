"""JWT login for staff (admin) users. Dashboards themselves are public."""
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView


class StaffTokenSerializer(TokenObtainPairSerializer):
    """Only staff accounts may obtain tokens — the public never needs one."""

    default_error_messages = {"no_active_account": "Incorrect username or password, or not a staff account."}

    def validate(self, attrs):
        data = super().validate(attrs)
        if not self.user.is_staff:
            from rest_framework_simplejwt.exceptions import AuthenticationFailed

            raise AuthenticationFailed(self.error_messages["no_active_account"], "no_active_account")
        data["user"] = {"username": self.user.username, "is_staff": True,
                        "is_superuser": self.user.is_superuser, "full_name": self.user.get_full_name()}
        return data


class LoginView(TokenObtainPairView):
    serializer_class = StaffTokenSerializer
    throttle_scope = "login"

    @extend_schema(tags=["auth"], summary="Staff login → access + refresh JWT")
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)


class RefreshView(TokenRefreshView):
    @extend_schema(tags=["auth"], summary="Refresh the access token")
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["auth"], summary="Current user", responses=OpenApiTypes.OBJECT)
    def get(self, request):
        u = request.user
        return Response({"username": u.username, "is_staff": u.is_staff, "is_superuser": u.is_superuser,
                         "full_name": u.get_full_name()})
