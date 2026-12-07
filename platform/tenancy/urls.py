from django.urls import path

from tenancy.views import CurrentCompanyProfileView, CurrentTenantView, SampleCompanyView

urlpatterns = [
    path("current/", CurrentTenantView.as_view(), name="current-tenant"),
    path("sample/", SampleCompanyView.as_view(), name="sample-company"),
    path("company-profile/", CurrentCompanyProfileView.as_view(), name="company-profile"),
]
