from django.db import models
from django.utils import timezone
from datetime import timedelta

class Category(models.Model):
    categoryid = models.CharField(db_column='CategoryID', primary_key=True, max_length=10, db_collation='Vietnamese_CI_AS')  # Field name made lowercase.
    name = models.CharField(db_column='Name', max_length=30, db_collation='Vietnamese_CI_AS')  # Field name made lowercase.
    description = models.TextField(db_column='Description', db_collation='Vietnamese_CI_AS', blank=True, null=True)  # Field name made lowercase.

    class Meta:
        managed = True
        db_table = 'CATEGORY'


class Favorites(models.Model):
    favoriteid = models.CharField(db_column='FavoriteID', primary_key=True, max_length=10, db_collation='Vietnamese_CI_AS')  # Field name made lowercase.
    userid = models.ForeignKey('Users', models.DO_NOTHING, db_column='UserID')  # Field name made lowercase.
    roompostid = models.ForeignKey('RoomPost', models.DO_NOTHING, db_column='RoomPostID')  # Field name made lowercase.
    savedat = models.DateTimeField(db_column='SavedAT', blank=True, null=True)  # Field name made lowercase.

    class Meta:
        managed = True
        db_table = 'FAVORITES'
        unique_together = (('userid', 'roompostid'),)


class Images(models.Model):
    imageid = models.CharField(db_column='ImageID', primary_key=True, max_length=10, db_collation='Vietnamese_CI_AS')  # Field name made lowercase.
    imageurl = models.CharField(db_column='ImageURL', max_length=255, db_collation='Vietnamese_CI_AS')  # Field name made lowercase.
    roomid = models.ForeignKey('Room', models.DO_NOTHING, db_column='RoomID')  # Field name made lowercase.

    class Meta:
        managed = True
        db_table = 'IMAGES'


class Packet(models.Model):
    packageid = models.CharField(db_column='PackageID', primary_key=True, max_length=10, db_collation='Vietnamese_CI_AS')  # Field name made lowercase.
    packagename = models.CharField(db_column='PackageName', max_length=100, db_collation='Vietnamese_CI_AS')  # Field name made lowercase.
    description = models.TextField(db_column='Description', db_collation='Vietnamese_CI_AS', blank=True, null=True)  # Field name made lowercase.
    price = models.DecimalField(db_column='Price', max_digits=19, decimal_places=4)  # Field name made lowercase.
    postlimit = models.IntegerField(db_column='PostLimit')  # Field name made lowercase.
    durationdays = models.IntegerField(db_column='DurationDays')  # Field name made lowercase.
    prioritylevel = models.IntegerField(db_column='PriorityLevel')  # Field name made lowercase.
    status = models.SmallIntegerField(db_column='Status')  # Field name made lowercase.

    class Meta:
        managed = True
        db_table = 'PACKET'


class Payments(models.Model):
    paymentid = models.CharField(db_column='PaymentID', primary_key=True, max_length=10, db_collation='Vietnamese_CI_AS')  # Field name made lowercase.
    userid = models.ForeignKey('Users', models.DO_NOTHING, db_column='UserID')  # Field name made lowercase.
    paymenttypeid = models.ForeignKey('PaymentType', models.DO_NOTHING, db_column='PaymentTypeID')  # Field name made lowercase.
    roompostid = models.ForeignKey('RoomPost', models.DO_NOTHING, db_column='RoomPostID', blank=True, null=True)  # Field name made lowercase.
    userpacketid = models.ForeignKey('UserPacket', models.DO_NOTHING, db_column='UserPacketID', blank=True, null=True)  # Field name made lowercase.
    amount = models.DecimalField(db_column='Amount', max_digits=10, decimal_places=2)  # Field name made lowercase.
    paymentdate = models.DateTimeField(db_column='PaymentDATE')  # Field name made lowercase.
    status = models.SmallIntegerField(db_column='Status')  # Field name made lowercase.
    note = models.TextField(db_column='Note', db_collation='Vietnamese_CI_AS', blank=True, null=True)  # Field name made lowercase.

    class Meta:
        managed = True
        db_table = 'PAYMENTS'

    def save(self, *args, **kwargs):
        # Kiểm tra nếu đây là bản ghi cũ đang được cập nhật
        if self.pk:
            try:
                old_status = Payments.objects.get(pk=self.pk).status
                # Nếu Admin đổi Status từ 0 sang 1
                if old_status == 0 and int(self.status) == 1:
                    if self.userpacketid:
                        up = self.userpacketid
                        pk = up.packageid  # Lấy thông tin gói gốc (Packet)

                        # Cập nhật quyền lợi thực tế
                        up.remainingpost = pk.postlimit
                        up.status = 1
                        up.startdate = timezone.now()
                        up.enddate = timezone.now() + timedelta(days=pk.durationdays)
                        up.save()
            except Payments.DoesNotExist:
                pass

        super(Payments, self).save(*args, **kwargs)


class PaymentType(models.Model):
    paymenttypeid = models.CharField(db_column='PaymentTypeID', primary_key=True, max_length=10, db_collation='Vietnamese_CI_AS')  # Field name made lowercase.
    name = models.CharField(db_column='Name', max_length=20, db_collation='Vietnamese_CI_AS')  # Field name made lowercase.
    description = models.TextField(db_column='Description', db_collation='Vietnamese_CI_AS', blank=True, null=True)  # Field name made lowercase.

    class Meta:
        managed = True
        db_table = 'PAYMENT_TYPE'


class PostPriority(models.Model):
    priorityid = models.CharField(db_column='PriorityID', primary_key=True, max_length=10, db_collation='Vietnamese_CI_AS')  # Field name made lowercase.
    priorityname = models.CharField(db_column='PriorityName', max_length=30, db_collation='Vietnamese_CI_AS')  # Field name made lowercase.
    price = models.DecimalField(db_column='Price', max_digits=10, decimal_places=2)  # Field name made lowercase.
    displayorder = models.IntegerField(db_column='DisplayOrder')  # Field name made lowercase.
    description = models.TextField(db_column='Description', db_collation='Vietnamese_CI_AS', blank=True, null=True)  # Field name made lowercase.

    class Meta:
        managed = True
        db_table = 'POST_PRIORITY'


class Report(models.Model):
    reportid = models.CharField(db_column='ReportID', primary_key=True, max_length=10, db_collation='Vietnamese_CI_AS')  # Field name made lowercase.
    reason = models.TextField(db_column='Reason', db_collation='Vietnamese_CI_AS')  # Field name made lowercase.
    createat = models.DateTimeField(db_column='CreateAT', blank=True, null=True)  # Field name made lowercase.
    roompostid = models.ForeignKey('RoomPost', models.DO_NOTHING, db_column='RoomPostID')  # Field name made lowercase.
    userid = models.ForeignKey('Users', models.DO_NOTHING, db_column='UserID')  # Field name made lowercase.

    class Meta:
        managed = True
        db_table = 'REPORT'


class Room(models.Model):
    roomid = models.CharField(db_column='RoomID', primary_key=True, max_length=10, db_collation='Vietnamese_CI_AS')  # Field name made lowercase.
    roomname = models.CharField(db_column='RoomName', max_length=150, db_collation='Vietnamese_CI_AS')  # Field name made lowercase.
    city = models.CharField(db_column='City', max_length=100, db_collation='Vietnamese_CI_AS')  # Field name made lowercase.
    district = models.CharField(db_column='District', max_length=100, db_collation='Vietnamese_CI_AS')  # Field name made lowercase.
    ward = models.CharField(db_column='Ward', max_length=100, db_collation='Vietnamese_CI_AS')  # Field name made lowercase.
    street = models.CharField(db_column='Street', max_length=200, db_collation='Vietnamese_CI_AS')  # Field name made lowercase.
    area = models.FloatField(db_column='Area')  # Field name made lowercase.
    description = models.TextField(db_column='Description', db_collation='Vietnamese_CI_AS', blank=True, null=True)  # Field name made lowercase.
    status = models.SmallIntegerField(db_column='Status')  # Field name made lowercase.
    createat = models.DateTimeField(db_column='CreateAT', blank=True, null=True)  # Field name made lowercase.
    userid = models.ForeignKey('Users', models.DO_NOTHING, db_column='UserID')  # Field name made lowercase.
    categoryid = models.ForeignKey(Category, models.DO_NOTHING, db_column='CategoryID')  # Field name made lowercase.

    class Meta:
        managed = True
        db_table = 'ROOM'


class RoomPost(models.Model):
    roompostid = models.CharField(db_column='RoomPostID', primary_key=True, max_length=10, db_collation='Vietnamese_CI_AS')  # Field name made lowercase.
    userid = models.ForeignKey('Users', models.DO_NOTHING, db_column='UserID')  # Field name made lowercase.
    title = models.CharField(db_column='Title', max_length=200, db_collation='Vietnamese_CI_AS')  # Field name made lowercase.
    description = models.TextField(db_column='Description', db_collation='Vietnamese_CI_AS', blank=True, null=True)  # Field name made lowercase.
    price = models.DecimalField(db_column='Price', max_digits=10, decimal_places=2)  # Field name made lowercase.
    timestart = models.DateTimeField(db_column='TimeStart')  # Field name made lowercase.
    timestop = models.DateTimeField(db_column='TimeStop')  # Field name made lowercase.
    status = models.SmallIntegerField(db_column='Status')  # Field name made lowercase.
    roomid = models.ForeignKey(Room, models.DO_NOTHING, db_column='RoomID')  # Field name made lowercase.
    priorityid = models.ForeignKey(PostPriority, models.DO_NOTHING, db_column='PriorityID')  # Field name made lowercase.
    note = models.TextField(db_column='Note', db_collation='Vietnamese_CI_AS', blank=True, null=True)  # Field name made lowercase.
    userpacketid = models.ForeignKey('UserPacket', models.DO_NOTHING, db_column='UserPacketID', blank=True, null=True)  # Field name made lowercase.

    class Meta:
        managed = True
        db_table = 'ROOM_POST'


class Users(models.Model):
    userid = models.CharField(db_column='UserID', primary_key=True, max_length=10, db_collation='Vietnamese_CI_AS')  # Field name made lowercase.
    username = models.CharField(db_column='Username', max_length=50, db_collation='Vietnamese_CI_AS')  # Field name made lowercase.
    password = models.CharField(db_column='Password', max_length=255, db_collation='Vietnamese_CI_AS')  # Field name made lowercase.
    fullname = models.CharField(db_column='FullName', max_length=50, db_collation='Vietnamese_CI_AS')  # Field name made lowercase.
    email = models.CharField(db_column='Email', max_length=100, db_collation='Vietnamese_CI_AS')  # Field name made lowercase.
    phone = models.CharField(db_column='Phone', max_length=15, db_collation='Vietnamese_CI_AS')  # Field name made lowercase.
    role = models.CharField(db_column='Role', max_length=20, db_collation='Vietnamese_CI_AS')  # Field name made lowercase.
    address = models.CharField(db_column='Address', max_length=100, db_collation='Vietnamese_CI_AS', blank=True, null=True)  # Field name made lowercase.
    avatar = models.CharField(db_column='Avatar', max_length=255, db_collation='Vietnamese_CI_AS', blank=True, null=True)  # Field name made lowercase.
    createat = models.DateTimeField(db_column='CreateAT', blank=True, null=True)  # Field name made lowercase.
    status = models.SmallIntegerField(db_column='Status')  # Field name made lowercase.

    class Meta:
        managed = True
        db_table = 'USERS'


class UserPacket(models.Model):
    userpacketid = models.CharField(db_column='UserPacketID', primary_key=True, max_length=10, db_collation='Vietnamese_CI_AS')  # Field name made lowercase.
    remainingpost = models.IntegerField(db_column='RemainingPOST')  # Field name made lowercase.
    startdate = models.DateTimeField(db_column='StartDATE')  # Field name made lowercase.
    enddate = models.DateTimeField(db_column='EndDATE')  # Field name made lowercase.
    status = models.SmallIntegerField(db_column='Status')  # Field name made lowercase.
    userid = models.ForeignKey(Users, models.DO_NOTHING, db_column='UserID')  # Field name made lowercase.
    packageid = models.ForeignKey(Packet, models.DO_NOTHING, db_column='PackageID')  # Field name made lowercase.

    class Meta:
        managed = True
        db_table = 'USER_PACKET'


class ViewHistory(models.Model):
    viewid = models.CharField(db_column='ViewID', primary_key=True, max_length=10, db_collation='Vietnamese_CI_AS')  # Field name made lowercase.
    roompostid = models.ForeignKey(RoomPost, models.DO_NOTHING, db_column='RoomPostID')  # Field name made lowercase.
    userid = models.ForeignKey(Users, models.DO_NOTHING, db_column='UserID')  # Field name made lowercase.
    viewedat = models.DateTimeField(db_column='ViewedAT', blank=True, null=True)  # Field name made lowercase.
    actiontype = models.CharField(db_column='ActionType', max_length=20, db_collation='Vietnamese_CI_AS')  # Field name made lowercase.

    class Meta:
        managed = True
        db_table = 'VIEW_HISTORY'
