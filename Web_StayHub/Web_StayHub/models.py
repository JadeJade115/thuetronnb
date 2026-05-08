from django.db import models
from django.utils import timezone
from datetime import timedelta

class Category(models.Model):
    categoryid = models.CharField(db_column='CategoryID', primary_key=True, max_length=10, db_collation='Vietnamese_CI_AS', verbose_name="Mã danh mục")
    name = models.CharField(db_column='Name', max_length=30, db_collation='Vietnamese_CI_AS', verbose_name="Tên danh mục")
    description = models.TextField(db_column='Description', db_collation='Vietnamese_CI_AS', blank=True, null=True, verbose_name="Mô tả")

    class Meta:
        managed = True
        db_table = 'CATEGORY'
        verbose_name = "Danh mục"
        verbose_name_plural = "Danh mục"

    def __str__(self):
        return self.name


class Favorites(models.Model):
    favoriteid = models.CharField(db_column='FavoriteID', primary_key=True, max_length=10, db_collation='Vietnamese_CI_AS', verbose_name="Mã yêu thích")
    userid = models.ForeignKey('Users', models.DO_NOTHING, db_column='UserID', verbose_name="Người dùng")
    roompostid = models.ForeignKey('RoomPost', models.DO_NOTHING, db_column='RoomPostID', verbose_name="Tin đăng")
    savedat = models.DateTimeField(db_column='SavedAT', blank=True, null=True, verbose_name="Ngày lưu")

    class Meta:
        managed = True
        db_table = 'FAVORITES'
        unique_together = (('userid', 'roompostid'),)
        verbose_name = "Tin đã lưu"
        verbose_name_plural = "Tin đã lưu"


class Images(models.Model):
    imageid = models.CharField(db_column='ImageID', primary_key=True, max_length=10, db_collation='Vietnamese_CI_AS', verbose_name="Mã ảnh")
    imageurl = models.CharField(db_column='ImageURL', max_length=255, db_collation='Vietnamese_CI_AS', verbose_name="Đường dẫn ảnh")
    roomid = models.ForeignKey('Room', models.DO_NOTHING, db_column='RoomID', verbose_name="Phòng")

    class Meta:
        managed = True
        db_table = 'IMAGES'
        verbose_name = "Hình ảnh"
        verbose_name_plural = "Hình ảnh"


class Packet(models.Model):
    packageid = models.CharField(db_column='PackageID', primary_key=True, max_length=10, db_collation='Vietnamese_CI_AS', verbose_name="Mã gói")
    packagename = models.CharField(db_column='PackageName', max_length=100, db_collation='Vietnamese_CI_AS', verbose_name="Tên gói")
    description = models.TextField(db_column='Description', db_collation='Vietnamese_CI_AS', blank=True, null=True, verbose_name="Mô tả")
    price = models.DecimalField(db_column='Price', max_digits=19, decimal_places=4, verbose_name="Giá tiền")
    postlimit = models.IntegerField(db_column='PostLimit', verbose_name="Giới hạn tin đăng")
    durationdays = models.IntegerField(db_column='DurationDays', verbose_name="Thời hạn (ngày)")
    prioritylevel = models.IntegerField(db_column='PriorityLevel', verbose_name="Cấp độ ưu tiên")
    status = models.SmallIntegerField(db_column='Status', verbose_name="Trạng thái (1: Hiện, 0: Ẩn)")

    class Meta:
        managed = True
        db_table = 'PACKET'
        verbose_name = "Gói tin"
        verbose_name_plural = "Gói tin"

    def __str__(self):
        return self.packagename


class Payments(models.Model):
    paymentid = models.CharField(db_column='PaymentID', primary_key=True, max_length=10, db_collation='Vietnamese_CI_AS', verbose_name="Mã thanh toán")
    userid = models.ForeignKey('Users', models.DO_NOTHING, db_column='UserID', verbose_name="Người dùng")
    paymenttypeid = models.ForeignKey('PaymentType', models.DO_NOTHING, db_column='PaymentTypeID', verbose_name="Phương thức")
    roompostid = models.ForeignKey('RoomPost', models.DO_NOTHING, db_column='RoomPostID', blank=True, null=True, verbose_name="Tin đăng")
    userpacketid = models.ForeignKey('UserPacket', models.DO_NOTHING, db_column='UserPacketID', blank=True, null=True, verbose_name="Gói dịch vụ")
    amount = models.DecimalField(db_column='Amount', max_digits=10, decimal_places=2, verbose_name="Số tiền")
    paymentdate = models.DateTimeField(db_column='PaymentDATE', verbose_name="Ngày thanh toán")
    status = models.SmallIntegerField(db_column='Status', verbose_name="Trạng thái (1: Xong, 0: Chờ)")
    note = models.TextField(db_column='Note', db_collation='Vietnamese_CI_AS', blank=True, null=True, verbose_name="Ghi chú")

    class Meta:
        managed = True
        db_table = 'PAYMENTS'
        verbose_name = "Thanh toán"
        verbose_name_plural = "Thanh toán"

    @property
    def service_name(self):
        if self.userpacketid and self.userpacketid.packageid:
            return self.userpacketid.packageid.packagename
        if self.roompostid and self.roompostid.priorityid:
            return f"Tin lẻ - {self.roompostid.priorityid.priorityname}"
        return "Thanh toán tin lẻ"

    def save(self, *args, **kwargs):
        # Kiểm tra nếu đây là bản ghi cũ đang được cập nhật
        if self.pk:
            try:
                # Lấy bản ghi cũ từ DB để so sánh status
                old_instance = Payments.objects.get(pk=self.pk)
                old_status = old_instance.status
                
                # Nếu Admin hoặc Hệ thống (VNPay) đổi Status từ 0 (Chờ) sang 1 (Xong)
                if old_status == 0 and int(self.status) == 1:
                    if self.userpacketid:
                        up = self.userpacketid
                        pk = up.packageid  # Gói gốc (Packet)

                        # 1. Kích hoạt gói của người dùng
                        up.status = 1
                        up.remainingpost = pk.postlimit # Gán số tin mặc định của gói
                        up.startdate = timezone.now()
                        up.enddate = timezone.now() + timedelta(days=pk.durationdays)

                        # 2. Nếu thanh toán này đi kèm với 1 tin đăng cụ thể (Upgrade tin từ gói)
                        if self.roompostid:
                            post = self.roompostid
                            post.userpacketid = up
                            post.status = 1 # Duyệt tin ngay lập tức
                            post.timestart = timezone.now()
                            post.timestop = timezone.now() + timedelta(days=pk.durationdays)

                            # Tự động map Priority theo loại Gói đã mua
                            mapping = {
                                'PK_VIPNB': 'P01',
                                'PK_VIP1': 'P02',
                                'PK_VIP2': 'P03',
                                'PK_VIP3': 'P04',
                                'PK_FREE': 'P05',
                            }
                            pkg_id = str(pk.packageid).strip()
                            p_id = mapping.get(pkg_id, 'P05')

                            from django.apps import apps
                            PostPriority = apps.get_model('Web_StayHub', 'PostPriority')
                            priority_obj = PostPriority.objects.filter(priorityid=p_id).first()
                            if priority_obj:
                                post.priorityid = priority_obj
                            
                            post.save()
                            up.remainingpost -= 1 # Trừ 1 tin vì đã dùng cho bài này

                        up.save()

                    # --- LOGIC MỚI: Thanh toán cho tin lẻ (Không dùng gói) ---
                    elif self.roompostid and not self.userpacketid:
                        post = self.roompostid
                        
                        # Đọc mã Priority từ ghi chú (Tag [PRIORITY:XXX])
                        p_id = 'P05' # Mặc định là tin thường
                        if self.note and '[PRIORITY:' in self.note:
                            try:
                                start = self.note.find('[PRIORITY:') + 10
                                end = self.note.find(']', start)
                                p_id = self.note[start:end].strip()
                            except:
                                pass

                        from django.apps import apps
                        PostPriority = apps.get_model('Web_StayHub', 'PostPriority')
                        priority_obj = PostPriority.objects.filter(priorityid=p_id).first()
                        
                        if priority_obj:
                            post.priorityid = priority_obj
                        
                        post.status = 1 # Duyệt tin ngay lập tức
                        post.timestart = timezone.now()
                        # Lấy thời hạn từ chính bảng PostPriority đã cấu hình
                        duration = priority_obj.duration_days if priority_obj else 10
                        post.timestop = timezone.now() + timedelta(days=duration)
                        post.save()
            except Payments.DoesNotExist:
                pass

        super(Payments, self).save(*args, **kwargs)



class PaymentType(models.Model):
    paymenttypeid = models.CharField(db_column='PaymentTypeID', primary_key=True, max_length=10, db_collation='Vietnamese_CI_AS', verbose_name="Mã phương thức")
    name = models.CharField(db_column='Name', max_length=20, db_collation='Vietnamese_CI_AS', verbose_name="Tên phương thức")
    description = models.TextField(db_column='Description', db_collation='Vietnamese_CI_AS', blank=True, null=True, verbose_name="Mô tả")

    class Meta:
        managed = True
        db_table = 'PAYMENT_TYPE'
        verbose_name = "Phương thức thanh toán"
        verbose_name_plural = "Phương thức thanh toán"


class PostPriority(models.Model):
    priorityid = models.CharField(db_column='PriorityID', primary_key=True, max_length=10, db_collation='Vietnamese_CI_AS', verbose_name="Mã ưu tiên")
    priorityname = models.CharField(db_column='PriorityName', max_length=30, db_collation='Vietnamese_CI_AS', verbose_name="Tên mức ưu tiên")
    price = models.DecimalField(db_column='Price', max_digits=10, decimal_places=2, verbose_name="Giá tiền")
    duration_days = models.IntegerField(db_column='DurationDays', default=30, verbose_name="Số ngày hiển thị")
    displayorder = models.IntegerField(db_column='DisplayOrder', verbose_name="Thứ tự hiển thị")
    description = models.TextField(db_column='Description', db_collation='Vietnamese_CI_AS', blank=True, null=True, verbose_name="Mô tả")

    class Meta:
        managed = True
        db_table = 'POST_PRIORITY'
        verbose_name = "Độ ưu tiên"
        verbose_name_plural = "Độ ưu tiên"

    def __str__(self):
        return self.priorityname


class Report(models.Model):
    reportid = models.CharField(db_column='ReportID', primary_key=True, max_length=10, db_collation='Vietnamese_CI_AS', verbose_name="Mã báo cáo")
    reason = models.TextField(db_column='Reason', db_collation='Vietnamese_CI_AS', verbose_name="Lý do báo cáo")
    createat = models.DateTimeField(db_column='CreateAT', blank=True, null=True, verbose_name="Ngày tạo")
    roompostid = models.ForeignKey('RoomPost', models.DO_NOTHING, db_column='RoomPostID', verbose_name="Tin đăng bị báo cáo")
    userid = models.ForeignKey('Users', models.DO_NOTHING, db_column='UserID', verbose_name="Người báo cáo")
    status = models.SmallIntegerField(db_column='Status', default=0, verbose_name="Trạng thái (0: Chờ, 1: Đã xử lý, 2: Bỏ qua)")

    class Meta:
        managed = True
        db_table = 'REPORT'
        verbose_name = "Báo cáo tin đăng"
        verbose_name_plural = "Báo cáo tin đăng"


class Contact(models.Model):
    contactid = models.CharField(db_column='ContactID', primary_key=True, max_length=10, db_collation='Vietnamese_CI_AS', verbose_name="Mã liên hệ")
    fullname = models.CharField(db_column='FullName', max_length=100, db_collation='Vietnamese_CI_AS', verbose_name="Họ và tên")
    email = models.EmailField(db_column='Email', max_length=100, db_collation='Vietnamese_CI_AS', verbose_name="Email")
    subject = models.CharField(db_column='Subject', max_length=200, db_collation='Vietnamese_CI_AS', verbose_name="Tiêu đề")
    message = models.TextField(db_column='Message', db_collation='Vietnamese_CI_AS', verbose_name="Nội dung")
    createat = models.DateTimeField(db_column='CreateAT', auto_now_add=True, verbose_name="Ngày gửi")
    status = models.SmallIntegerField(db_column='Status', default=0, verbose_name="Trạng thái (0: Mới, 1: Đã phản hồi)")

    class Meta:
        managed = True
        db_table = 'CONTACT'
        verbose_name = "Liên hệ"
        verbose_name_plural = "Liên hệ"


class Room(models.Model):
    roomid = models.CharField(db_column='RoomID', primary_key=True, max_length=10, db_collation='Vietnamese_CI_AS', verbose_name="Mã phòng")
    roomname = models.CharField(db_column='RoomName', max_length=150, db_collation='Vietnamese_CI_AS', verbose_name="Tên phòng")
    city = models.CharField(db_column='City', max_length=100, db_collation='Vietnamese_CI_AS', verbose_name="Tỉnh/Thành phố")
    district = models.CharField(db_column='District', max_length=100, db_collation='Vietnamese_CI_AS', verbose_name="Quận/Huyện")
    ward = models.CharField(db_column='Ward', max_length=100, db_collation='Vietnamese_CI_AS', verbose_name="Phường/Xã")
    street = models.CharField(db_column='Street', max_length=200, db_collation='Vietnamese_CI_AS', verbose_name="Số nhà, đường")
    area = models.FloatField(db_column='Area', verbose_name="Diện tích (m2)")
    description = models.TextField(db_column='Description', db_collation='Vietnamese_CI_AS', blank=True, null=True, verbose_name="Mô tả")
    status = models.SmallIntegerField(db_column='Status', verbose_name="Trạng thái (1: Trống, 0: Đã thuê)")
    createat = models.DateTimeField(db_column='CreateAT', blank=True, null=True, verbose_name="Ngày tạo")
    userid = models.ForeignKey('Users', models.DO_NOTHING, db_column='UserID', verbose_name="Người đăng")
    categoryid = models.ForeignKey(Category, models.DO_NOTHING, db_column='CategoryID', verbose_name="Danh mục")

    class Meta:
        managed = True
        db_table = 'ROOM'
        verbose_name = "Phòng"
        verbose_name_plural = "Phòng"

    def __str__(self):
        return f"{self.roomname} ({self.roomid})"


class RoomPost(models.Model):
    roompostid = models.CharField(db_column='RoomPostID', primary_key=True, max_length=10, db_collation='Vietnamese_CI_AS', verbose_name="Mã tin đăng")
    userid = models.ForeignKey('Users', models.DO_NOTHING, db_column='UserID', verbose_name="Người đăng")
    title = models.CharField(db_column='Title', max_length=200, db_collation='Vietnamese_CI_AS', verbose_name="Tiêu đề tin")
    description = models.TextField(db_column='Description', db_collation='Vietnamese_CI_AS', blank=True, null=True, verbose_name="Nội dung mô tả")
    price = models.DecimalField(db_column='Price', max_digits=10, decimal_places=2, verbose_name="Giá cho thuê")
    timestart = models.DateTimeField(db_column='TimeStart', verbose_name="Thời gian bắt đầu")
    timestop = models.DateTimeField(db_column='TimeStop', verbose_name="Thời gian kết thúc")
    status = models.SmallIntegerField(db_column='Status', verbose_name="Trạng thái (1: Duyệt, 2: Chờ, 0: Khóa)")
    roomid = models.ForeignKey(Room, models.DO_NOTHING, db_column='RoomID', verbose_name="Thông tin phòng")
    priorityid = models.ForeignKey(PostPriority, models.DO_NOTHING, db_column='PriorityID', verbose_name="Mức ưu tiên")
    note = models.TextField(db_column='Note', db_collation='Vietnamese_CI_AS', blank=True, null=True, verbose_name="Ghi chú admin")
    userpacketid = models.ForeignKey('UserPacket', models.DO_NOTHING, db_column='UserPacketID', blank=True, null=True, verbose_name="Gói dịch vụ đã dùng")
    viewcount = models.IntegerField(db_column='ViewCount', default=0, verbose_name="Số lượt xem")

    class Meta:
        managed = True
        db_table = 'ROOM_POST'
        verbose_name = "Tin đăng"
        verbose_name_plural = "Tin đăng"

    def __str__(self):
        return self.title


class Users(models.Model):
    userid = models.CharField(db_column='UserID', primary_key=True, max_length=10, db_collation='Vietnamese_CI_AS', verbose_name="Mã người dùng")
    username = models.CharField(db_column='Username', max_length=50, db_collation='Vietnamese_CI_AS', verbose_name="Tên đăng nhập")
    password = models.CharField(db_column='Password', max_length=255, db_collation='Vietnamese_CI_AS', verbose_name="Mật khẩu")
    fullname = models.CharField(db_column='FullName', max_length=50, db_collation='Vietnamese_CI_AS', verbose_name="Họ và tên")
    email = models.CharField(db_column='Email', max_length=100, db_collation='Vietnamese_CI_AS', verbose_name="Email")
    phone = models.CharField(db_column='Phone', max_length=15, db_collation='Vietnamese_CI_AS', verbose_name="Số điện thoại")
    role = models.CharField(db_column='Role', max_length=20, db_collation='Vietnamese_CI_AS', verbose_name="Vai trò")
    address = models.CharField(db_column='Address', max_length=100, db_collation='Vietnamese_CI_AS', blank=True, null=True, verbose_name="Địa chỉ")
    avatar = models.CharField(db_column='Avatar', max_length=255, db_collation='Vietnamese_CI_AS', blank=True, null=True, verbose_name="Ảnh đại diện (URL)")
    createat = models.DateTimeField(db_column='CreateAT', blank=True, null=True, verbose_name="Ngày tham gia")
    status = models.SmallIntegerField(db_column='Status', verbose_name="Trạng thái (1: Hoạt động, 0: Khóa)")

    class Meta:
        managed = True
        db_table = 'USERS'
        verbose_name = "Người dùng"
        verbose_name_plural = "Người dùng"

    def __str__(self):
        return f"{self.fullname} ({self.userid})"


class UserPacket(models.Model):
    userpacketid = models.CharField(db_column='UserPacketID', primary_key=True, max_length=10, db_collation='Vietnamese_CI_AS', verbose_name="Mã gói người dùng")
    remainingpost = models.IntegerField(db_column='RemainingPOST', verbose_name="Số tin còn lại")
    startdate = models.DateTimeField(db_column='StartDATE', verbose_name="Ngày bắt đầu")
    enddate = models.DateTimeField(db_column='EndDATE', verbose_name="Ngày kết thúc")
    status = models.SmallIntegerField(db_column='Status', verbose_name="Trạng thái (1: Đang dùng, 0: Hết hạn)")
    userid = models.ForeignKey(Users, models.DO_NOTHING, db_column='UserID', verbose_name="Người dùng")
    packageid = models.ForeignKey(Packet, models.DO_NOTHING, db_column='PackageID', verbose_name="Gói dịch vụ")

    class Meta:
        managed = True
        db_table = 'USER_PACKET'
        verbose_name = "Gói của người dùng"
        verbose_name_plural = "Gói của người dùng"

    def __str__(self):
        return f"{self.packageid.packagename} - {self.userid.fullname}"


class ViewHistory(models.Model):
    viewid = models.CharField(db_column='ViewID', primary_key=True, max_length=10, db_collation='Vietnamese_CI_AS')  # Field name made lowercase.
    roompostid = models.ForeignKey(RoomPost, models.DO_NOTHING, db_column='RoomPostID')  # Field name made lowercase.
    userid = models.ForeignKey(Users, models.DO_NOTHING, db_column='UserID')  # Field name made lowercase.
    viewedat = models.DateTimeField(db_column='ViewedAT', blank=True, null=True)  # Field name made lowercase.
    actiontype = models.CharField(db_column='ActionType', max_length=20, db_collation='Vietnamese_CI_AS')  # Field name made lowercase.

    class Meta:
        managed = True
        db_table = 'VIEW_HISTORY'
class Blog(models.Model):
    blogid = models.CharField(db_column='BlogID', primary_key=True, max_length=10, db_collation='Vietnamese_CI_AS', verbose_name="Mã bài viết")
    title = models.CharField(db_column='Title', max_length=255, db_collation='Vietnamese_CI_AS', verbose_name="Tiêu đề")
    summary = models.TextField(db_column='Summary', db_collation='Vietnamese_CI_AS', blank=True, null=True, verbose_name="Tóm tắt")
    content = models.TextField(db_column='Content', db_collation='Vietnamese_CI_AS', verbose_name="Nội dung")
    image = models.CharField(db_column='ImageURL', max_length=255, db_collation='Vietnamese_CI_AS', blank=True, null=True, verbose_name="Ảnh đại diện bài viết")
    createat = models.DateTimeField(db_column='CreateAT', auto_now_add=True, verbose_name="Ngày tạo")
    # Dùng CharField để khớp tuyệt đối với Collation của SQL Server, tránh lỗi FK mismatch
    userid = models.CharField(db_column='UserID', max_length=10, db_collation='Vietnamese_CI_AS', verbose_name="Mã tác giả")
    status = models.SmallIntegerField(db_column='Status', default=1, verbose_name="Trạng thái (1: Hiện, 0: Ẩn)")

    class Meta:
        managed = True
        db_table = 'BLOG'
        verbose_name = "Bài viết / Blog"
        verbose_name_plural = "Bài viết / Blog"

    def __str__(self):
        return self.title
    
    @property
    def author(self):
        return Users.objects.filter(userid=self.userid).first()
