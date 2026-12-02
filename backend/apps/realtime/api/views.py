"""Server-Sent Events stream + latest live readings + component status."""
from __future__ import annotations

import asyncio
import json

import redis.asyncio as aioredis
from django.conf import settings
from django.http import StreamingHttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView

from ..services import bus


async def live_stream(request):
    """`text/event-stream` of measurement / forecast / model events.

    Served by the ASGI server (uvicorn); one Redis subscription per client.
    """

    async def events():
        client = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
        pubsub = client.pubsub(ignore_subscribe_messages=True)
        await pubsub.subscribe(settings.REALTIME["LIVE_CHANNEL"])
        try:
            yield "retry: 5000\nevent: hello\ndata: {}\n\n"
            while True:
                msg = await pubsub.get_message(timeout=settings.REALTIME["SSE_KEEPALIVE_SECONDS"])
                if msg is None:
                    yield ": keep-alive\n\n"
                    continue
                try:
                    kind = json.loads(msg["data"]).get("type", "message")
                except ValueError:
                    kind = "message"
                yield f"event: {kind}\ndata: {msg['data']}\n\n"
        except asyncio.CancelledError:
            raise
        finally:
            await pubsub.unsubscribe()
            await pubsub.aclose()
            await client.aclose()

    response = StreamingHttpResponse(events(), content_type="text/event-stream")
    response["Cache-Control"] = "no-cache"
    response["X-Accel-Buffering"] = "no"
    return response


class LatestView(APIView):
    @extend_schema(tags=["live"], summary="Newest live reading of every node (database relay)",
                   responses=OpenApiTypes.OBJECT)
    def get(self, request):
        try:
            return Response({"nodes": bus.latest_all()})
        except Exception:
            return Response({"nodes": {}, "detail": "live bus unavailable"})


class StatusView(APIView):
    permission_classes = [IsAdminUser]

    @extend_schema(tags=["staff"], summary="Heartbeat of the forecast worker",
                   responses=OpenApiTypes.OBJECT)
    def get(self, request):
        return Response({"components": bus.heartbeats()})
