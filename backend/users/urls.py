from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
    TokenVerifyView,
)

from . import views

router = DefaultRouter()
router.register('majors', views.MajorViewSet, basename='major')
router.register('skills', views.SkillViewSet, basename='skill')
router.register('student-profiles', views.StudentProfileViewSet, basename='student-profile')
router.register('employer-profiles', views.EmployerProfileViewSet, basename='employer-profile')

urlpatterns = [
    path('', include(router.urls)),
    
    path('register/', views.register, name='register'),
    path('login/', views.login, name='login'),
    path('logout/', views.logout, name='logout'),
    path('change-password/', views.change_password, name='change-password'),
    path('current-user/', views.current_user, name='current-user'),
    
    path('token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('token/verify/', TokenVerifyView.as_view(), name='token_verify'),
]
