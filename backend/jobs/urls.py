from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register('', views.JobViewSet, basename='job')
router.register('applications', views.JobApplicationViewSet, basename='job-application')
router.register('assignments', views.JobAssignmentViewSet, basename='job-assignment')

urlpatterns = [
    path('', include(router.urls)),
]
