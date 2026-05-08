"""
URL configuration for Web_StayHub project.
"""
from django.contrib import admin
from django.urls import path
from django.shortcuts import redirect
from . import views
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    # --- GIAO DIỆN DASHBOARD HIỆN ĐẠI MỚI ---
    path('dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('dashboard/stats/revenue/', views.admin_revenue_report, name='admin_revenue_report'),
    path('dashboard/stats/packets/', views.admin_packet_report, name='admin_packet_report'),
    path('dashboard/stats/posts/', views.admin_post_report, name='admin_post_report'),
    path('dashboard/stats/transactions/', views.admin_transaction_report, name='admin_transaction_report'),
    
    # Quản lý (CRUD) giao diện mới - Đầy đủ các bảng
    path('dashboard/users/', views.admin_user_list, name='admin_user_list'),
    path('dashboard/posts/', views.admin_post_list, name='admin_post_list'),
    path('dashboard/rooms/', views.admin_room_list, name='admin_room_list'),
    path('dashboard/categories/', views.admin_category_list, name='admin_category_list'),
    path('dashboard/packets/', views.admin_packet_list, name='admin_packet_list'),
    path('dashboard/user-packets/', views.admin_user_packet_list, name='admin_user_packet_list'),
    path('dashboard/payments/', views.admin_payment_list, name='admin_payment_list'),
    path('dashboard/payment-types/', views.admin_payment_type_list, name='admin_payment_type_list'),
    path('dashboard/priorities/', views.admin_priority_list, name='admin_priority_list'),
    path('dashboard/blogs/', views.admin_blog_list, name='admin_blog_list'),

    # Cơ chế CRUD Chung (Thêm/Sửa/Xóa) cho mọi Model
    path('dashboard/manage/<str:model_name>/add/', views.admin_generic_edit, name='admin_generic_add'),
    path('dashboard/manage/<str:model_name>/edit/<str:pk>/', views.admin_generic_edit, name='admin_generic_edit'),
    path('dashboard/manage/<str:model_name>/delete/<str:pk>/', views.admin_generic_delete, name='admin_generic_delete'),
    
    # Thao tác nhanh cho Tin đăng
    path('dashboard/posts/toggle/<str:pk>/', views.admin_post_toggle_status, name='admin_post_toggle_status'),
    path('dashboard/images/delete/<str:pk>/', views.admin_delete_image, name='admin_delete_image'),

    # Giao diện Admin
    path('admin/login/', lambda request: redirect('/admin-core/login/?' + request.GET.urlencode())),
    path('admin/l', lambda request: redirect('/admin/')), # Sửa lỗi gõ nhầm /l
    path('admin/', views.admin_root_redirect), 
    path('admin-core/', admin.site.urls), 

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
    path('edit-post/<str:post_id>/', views.edit_room_post, name='edit_post'),
    path('contact/', views.contact_view, name='contact'),
    path('report-post/<str:post_id>/', views.report_post, name='report_post'),

    # Admin Reports & Contacts
    path('admin-custom/reports/', views.admin_report_list, name='admin_report_list'),
    path('admin-custom/reports/<str:report_id>/<str:action>/', views.admin_report_handle, name='admin_report_handle'),
    path('admin-custom/contacts/', views.admin_contact_list, name='admin_contact_list'),
    path('admin-custom/contacts/<str:contact_id>/handle/', views.admin_contact_handle, name='admin_contact_handle'),

    path('payment-return/', views.payment_return, name='payment_return'), # Hàm xử lý sau thanh toán
    path('vnpay_ipn/', views.payment_return, name='vnpay_ipn'),

    # --- Sửa & Xóa tin ---
    path('edit-post/<str:post_id>/', views.edit_room_post, name='edit_room_post'),
    path('delete-post/<str:post_id>/', views.delete_room_post, name='delete_room_post'),
    path('toggle-visibility/<str:post_id>/', views.toggle_post_visibility, name='toggle_visibility'),
    path('ai-chat/', views.ai_chat, name='ai_chat'),
    path('blog/', views.blog_list, name='blog_list'),
    path('blog/<str:blog_id>/', views.blog_detail, name='blog_detail'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)