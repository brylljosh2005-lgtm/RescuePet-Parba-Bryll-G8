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
    path('reports/', views.report_list, name='report_list'),
    path('reports/create/', views.report_create, name='report_create'),
    path('reports/<int:pk>/', views.report_detail, name='report_detail'),
    path('reports/<int:pk>/edit/', views.report_edit, name='report_edit'),
    path('reports/<int:pk>/cancel/', views.report_cancel, name='report_cancel'),
]
