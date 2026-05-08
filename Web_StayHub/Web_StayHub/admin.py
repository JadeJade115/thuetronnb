from django.contrib import admin
from .models import Users, Packet, UserPacket, Payments, Room, RoomPost, Category, PostPriority, PaymentType, Blog

# 1. Quản lý Người dùng
@admin.register(Users)
class UsersAdmin(admin.ModelAdmin):
    list_display = ('userid', 'fullname', 'phone', 'role', 'status')
    search_fields = ('fullname', 'phone')
    list_filter = ('role', 'status')

# 2. Quản lý Gói tin (Bảng giá)
@admin.register(Packet)
class PacketAdmin(admin.ModelAdmin):
    list_display = ('packageid', 'packagename', 'price', 'postlimit', 'durationdays')

# 3. Quản lý Gói tin của User (Tài sản user đã mua)
@admin.register(UserPacket)
class UserPacketAdmin(admin.ModelAdmin):
    list_display = ('userpacketid', 'userid', 'packageid', 'remainingpost', 'status', 'enddate')
    list_filter = ('status',)
    search_fields = ('userid__fullname', 'userpacketid')

# 4. Quản lý Thanh toán (QUAN TRỌNG: Nơi Bích duyệt Status)
@admin.register(Payments)
class PaymentsAdmin(admin.ModelAdmin):
    list_display = ('paymentid', 'userid', 'amount', 'paymentdate', 'status')
    list_filter = ('status', 'paymenttypeid')
    search_fields = ('paymentid', 'userid__fullname')
    # Cho phép sửa nhanh Status ngay tại danh sách
    list_editable = ('status',)

# 5. Quản lý Tin đăng
@admin.register(RoomPost)
class RoomPostAdmin(admin.ModelAdmin):
    list_display = ('roompostid', 'title', 'userid', 'status', 'priorityid', 'timestart')
    list_editable = ('status', 'priorityid')
    list_filter = ('status', 'priorityid')

# 6. Quản lý Blog / Kiến thức
@admin.register(Blog)
class BlogAdmin(admin.ModelAdmin):
    list_display = ('blogid', 'title', 'userid', 'createat', 'status')
    list_editable = ('status',)
    search_fields = ('title', 'summary')
    list_filter = ('status',)

# Đăng ký các bảng còn lại đơn giản
admin.site.register(Category)
admin.site.register(PostPriority)
admin.site.register(Room)
admin.site.register(PaymentType)