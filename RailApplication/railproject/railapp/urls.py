from django.urls import path
from . import views
from django.contrib.auth import views as auth_views

urlpatterns = [
    path('base', views.base, name='base'),
    path('', views.home, name='home'),
    path('register/', views.register, name='register'),
    path('login/', views.login_views, name='login'),
    path('logout/', views.user_logout, name='logout'),
    # Default Django login view for authentication redirects
    path('accounts/login/', auth_views.LoginView.as_view(template_name='login.html'), name='login_default'),

    # Train search and booking
path('invoice/<int:booking_id>/', views.download_invoice, name='download_invoice'),

    path('search/', views.search_trains, name='search_trains'),
    path('book/<int:train_id>/', views.book_ticket, name='book_ticket'),

    # Payment URLs
    path('payment/<int:booking_id>/', views.payment, name='payment'),
   # path('payment/<int:booking_id>/create/', views.create_payment, name='create_payment'),
#path('verify-payment/<int:booking_id>/', views.verify_payment, name='verify_payment'),
    # Booking and user management

    path('create-razorpay-order/<int:booking_id>/', views.create_razorpay_order, name='create_razorpay_order'),
    path('verify-razorpay-payment/<int:booking_id>/', views.verify_razorpay_payment, name='verify_razorpay_payment'),
    path('dashboard/', views.user_dashboard, name='user_dashboard'),
path('payment/<int:booking_id>/', views.payment, name='payment'),
    path('create-razorpay-order/<int:booking_id>/', views.create_razorpay_order, name='create_razorpay_order'),
    path('booking-confirmation/<str:pnr>/', views.booking_confirmation, name='booking_confirmation'),
    path('confirmation/<str:pnr>/', views.booking_confirmation, name='booking_confirmation'),
    path('dashboard/', views.user_dashboard, name='user_dashboard'),
    path('admin-dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('cancel/<int:booking_id>/', views.cancel_booking, name='cancel_booking'),
   # path('booking/<str:pnr>/', views.booking_detail, name='booking_detail'),
    path('pnr-status/', views.pnr_status, name='pnr_status'),
]