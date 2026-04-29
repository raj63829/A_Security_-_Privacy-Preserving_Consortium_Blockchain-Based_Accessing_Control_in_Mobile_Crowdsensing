from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),

    path('dashboard/', views.dashboard, name='dashboard'),

    path('data/upload/', views.upload_data, name='upload_data'),
    path('data/mine/', views.my_data, name='my_data'),
    path('data/browse/', views.browse_data, name='browse_data'),
    path('data/<int:pk>/view/', views.view_data, name='view_data'),
    path('data/<int:pk>/request/', views.request_access, name='request_access'),

    path('access/mine/', views.my_requests, name='my_requests'),
    path('access/manage/', views.manage_requests, name='manage_requests'),
    path('access/<int:pk>/<str:action>/', views.resolve_request, name='resolve_request'),

    path('blockchain/', views.blockchain_explorer, name='blockchain_explorer'),

    # REST API
    path('api/access/request/', views.api_request_access, name='api_request_access'),
    path('api/blockchain/status/', views.api_blockchain_status, name='api_blockchain_status'),
]
