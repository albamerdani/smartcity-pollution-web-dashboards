from django.urls import path

from . import views

urlpatterns = [
    path("overview/", views.OverviewView.as_view(), name="overview"),
    path("map/state/", views.MapStateView.as_view(), name="map-state"),
    path("nodes/", views.NodeListView.as_view(), name="nodes"),
    path("nodes/<str:name>/", views.NodeDetailView.as_view(), name="node-detail"),
    path("timeseries/", views.TimeSeriesView.as_view(), name="timeseries"),
    path("timeseries/nodes/", views.TimeSeriesByNodeView.as_view(), name="timeseries-nodes"),
    path("analytics/daily/", views.DailyView.as_view(), name="analytics-daily"),
    path("analytics/diurnal/", views.DiurnalView.as_view(), name="analytics-diurnal"),
    path("analytics/exceedances/", views.ExceedanceView.as_view(), name="analytics-exceedances"),
    path("staff/nodes/", views.StaffNodeHealthView.as_view(), name="staff-nodes"),
    path("staff/nodes/<str:name>/", views.StaffNodeDetailView.as_view(), name="staff-node-detail"),
]
