# dermaapp/urls.py
from django.urls import path
from . import views

urlpatterns = [
    path('auth/google-login/', views.google_login, name='google-login'),

    path('auth/register/', views.register_user, name='register_user'),
    path('auth/login/', views.login_user, name='login_user'),
    path('auth/profile/update/', views.update_user_profile, name='update_user_profile'),
    path('auth/account/delete/', views.delete_user_account, name='delete_user_account'),

    path('doctors/', views.get_all_doctors, name='get-all-doctors'),
    path('doctors/search/', views.search_doctors, name='search-doctors'),
    path('doctors/<int:doctor_id>/', views.get_doctor_by_id, name='get-doctor-by-id'),
    path('doctors/cities/', views.get_cities, name='get-cities'),
    path('doctors/specializations/', views.get_specializations, name='get-specializations'),
]