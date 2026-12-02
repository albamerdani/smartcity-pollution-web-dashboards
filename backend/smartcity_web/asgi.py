"""ASGI entry point (uvicorn). ASGI is required for the Server-Sent Events live stream."""
import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "smartcity_web.settings")
application = get_asgi_application()
