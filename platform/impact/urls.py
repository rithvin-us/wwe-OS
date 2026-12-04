from django.urls import path

from impact.views import ImpactBaselineView, ImpactInsightView, ImpactSummaryView

urlpatterns = [
    path("summary/", ImpactSummaryView.as_view(), name="impact-summary"),
    path("insight/", ImpactInsightView.as_view(), name="impact-insight"),
    path("baseline/", ImpactBaselineView.as_view(), name="impact-baseline"),
]
