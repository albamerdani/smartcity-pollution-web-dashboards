from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from ..services.config import public_config


class PublicConfigView(APIView):
    """Cities, parameters, colour bands, time windows and map settings."""

    @extend_schema(tags=["config"], summary="Front-end configuration (from config/*.yaml)",
                   responses=OpenApiTypes.OBJECT)
    def get(self, request):
        return Response(public_config())
