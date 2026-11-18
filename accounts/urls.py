from django.urls import path

from . import views

urlpatterns = [
    path('', views.register, name='home'),
    path('register/', views.register, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('dashboard/', views.dashboard_redirect, name='dashboard_redirect'),
    path('dashboard/community/', views.community_dashboard, name='community_dashboard'),
    path('dashboard/rescuer/', views.rescuer_dashboard, name='rescuer_dashboard'),
    path('profile/', views.profile, name='profile'),
]
