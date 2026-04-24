"""
URL configuration for Web_StayHub project.
"""
from django.contrib import admin
from django.urls import path
from . import views
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/packet-report/', views.admin_packet_report, name='admin_packet_report'),
    path('admin/post-report/', views.admin_post_report, name='admin_post_report'),
    path('admin/transaction-report/', views.admin_transaction_report, name='admin_transaction_report'),
    path('admin/', admin.site.urls), # Thêm link admin nếu cần

    # Trang chủ & Lọc theo danh mục
    path('', views.home, name='home'),
    path('category/<str:category_id>/', views.home, name='category_filter'),

    # Chi tiết tin đăng
    path('room/<str:roompostid>/', views.room_post_detail, name='room_detail'),

    # --- Hệ thống Tài khoản (Auth) ---
    # Phải khớp với các link href="{% url 'login' %}" trong base.html
    path('login/', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),
    path('logout/', views.logout_view, name='logout'),

    path('my-posts/', views.management_posts, name='management_posts'),

    path('dang-tin-moi/', views.post_room, name='post_room'),

    path('post/<str:roompostid>/', views.room_post_detail, name='room_post_detail'),

    path('bang-gia/', views.service_price, name='service_price'),

    path('profile/', views.user_profile, name='user_profile'),

    path('history/', views.view_history, name='view_history'),  # Tạm thời dẫn về home hoặc tạo view mới
    path('saved-search/', views.home, name='saved_search'),
    # Sửa từ views.home thành views.saved_posts_list
    path('saved-posts/', views.saved_posts_list, name='saved_posts'),

    # Đừng quên thêm path cho hàm xử lý nút bấm Tim (AJAX)
    path('toggle-save/<str:post_id>/', views.toggle_save_post, name='toggle_save'),
    path('toggle-favorite/<str:post_id>/', views.toggle_favorite, name='toggle_favorite'),
    path('transactions/', views.home, name='transaction_history'),
    path('recharge/', views.home, name='recharge'),

    path('thanh-toan/<str:package_id>/', views.payment_checkout, name='payment_checkout'),
    path('payment/history/', views.payment_history, name='payment_history'),
    path('my-packages/', views.my_packages, name='my_packages'),
    path('payment/post/<str:post_id>/', views.room_post_payment, name='room_post_payment'),
    path('tin-yeu-thich/', views.favorite_posts_list, name='favorite_posts'),


]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)