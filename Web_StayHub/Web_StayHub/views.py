
from datetime import timedelta
from django.shortcuts import render, get_object_or_404, redirect
from django.db.models import Q
from django.core.paginator import Paginator
from django.utils import timezone
from django.contrib import messages
# Đã sửa tên Model: Images, Payments, Users
from .models import (Room, RoomPost, Images, Category, Users, PostPriority, Packet, Payments, PaymentType, ViewHistory)
import uuid
import datetime


# ====================== DECORATOR KIỂM TRA ĐĂNG NHẬP THỦ CÔNG ======================
def login_required_custom(view_func):
    def wrapper_func(request, *args, **kwargs):
        if not request.session.get('user_id'):
            messages.warning(request, "Vui lòng đăng nhập để truy cập trang này!")
            return redirect('login')
        return view_func(request, *args, **kwargs)

    return wrapper_func


# ====================== TRANG CHỦ ======================
def home(request, category_id=None):
    # 1. Lấy params từ GET
    query = request.GET.get('q', '')
    city_name = request.GET.get('city', '')
    district_name = request.GET.get('district', '')
    price_range = request.GET.get('price', '')
    area_range = request.GET.get('area', '')
    sort_by = request.GET.get('sort', 'recommend')

    categories = Category.objects.all()
    selected_cate = category_id if category_id else request.GET.get('category', '')

    # 2. Khởi tạo QuerySet duy nhất
    # select_related giúp truy vấn nhanh hơn, tránh lỗi N+1
    room_posts = RoomPost.objects.filter(status=1).select_related(
        'roomid',
        'roomid__categoryid',
        'userid',
        'priorityid',
        'userpacketid__packageid'
    )

    # 3. Các bộ lọc tìm kiếm
    if query:
        room_posts = room_posts.filter(
            Q(title__icontains=query) |
            Q(description__icontains=query) |
            Q(roomid__district__icontains=query) |
            Q(roomid__city__icontains=query)
        )

    if selected_cate:
        room_posts = room_posts.filter(roomid__categoryid=selected_cate.strip())

    if city_name:
        room_posts = room_posts.filter(roomid__city__icontains=city_name)

    if district_name:
        room_posts = room_posts.filter(roomid__district__icontains=district_name)

    if price_range and '-' in price_range:
        try:
            p_min, p_max = price_range.split('-')
            room_posts = room_posts.filter(price__gte=float(p_min), price__lte=float(p_max))
        except (ValueError, TypeError): pass

    if area_range and '-' in area_range:
        try:
            a_min, a_max = area_range.split('-')
            room_posts = room_posts.filter(roomid__area__gte=float(a_min), roomid__area__lte=float(a_max))
        except (ValueError, TypeError): pass

    # 4. Logic Sắp xếp (Ưu tiên tin có DisplayOrder nhỏ nhất trước - tin VIP)
    if sort_by == 'newest':
        room_posts = room_posts.order_by('-timestart')
    elif sort_by == 'owner':
        room_posts = room_posts.filter(userid__role__icontains='Owner').order_by('-timestart')
    else:
        # Mặc định: Sắp xếp theo thứ tự hiển thị của gói tin, sau đó mới đến ngày đăng
        room_posts = room_posts.order_by('priorityid__displayorder', '-timestart')

    # 5. Xử lý dữ liệu hiển thị (Tiền tệ, Ảnh collage, Package ID)
    for post in room_posts:
        # Định dạng lại tiền thành triệu/tháng (ví dụ 3500000.0 -> 3.5)
        post.price_display = float(post.price) / 1000000

        # Làm sạch khoảng trắng của PackageID cho Template
        if post.userpacketid and post.userpacketid.packageid:
            post.pkg_code = post.userpacketid.packageid.packageid.strip()
        else:
            post.pkg_code = 'PK_FREE'

        # Xử lý lấy 3 ảnh cho gói VIP Nổi Bật (Collage)
        if post.pkg_code == 'PK_VIPNB':
            post.roomid.collage_images = post.roomid.images_set.all()[:3]

    # 6. Phân trang (Sử dụng room_posts đã được xử lý ở trên)
    paginator = Paginator(room_posts, 8)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    # 7. Xử lý Tin đã lưu (Mục này trong hàm home)
    list_favorite_ids = []
    user_id = request.session.get('user_id')

    if user_id:
        # Lấy list ID và dùng .strip() ngay lập tức
        raw_fav_ids = Favorites.objects.filter(
            userid__userid=user_id.strip()
        ).values_list('roompostid', flat=True)

        # Tạo list mới sạch sẽ
        list_favorite_ids = [str(fid).strip() for fid in raw_fav_ids]

    # 8. Trả về kết quả
    return render(request, 'home.html', {
        'posts': page_obj,
        'list_favorite_ids': list_favorite_ids,  # Gửi biến này ra ngoài
        'categories': categories,
        'sort_by': sort_by,
        'selected_city': city_name,
        'current_cate_id': selected_cate,
        'query': query,
    })



# ====================== CHI TIẾT BÀI ĐĂNG ======================

def room_post_detail(request, roompostid):
    """View chi tiết tin đăng phòng"""

    # ==================== 1. XỬ LÝ MÃ TIN ====================
    clean_id = str(roompostid).strip()

    # Lấy tin đăng (đây là nơi tạo biến post)
    post = get_object_or_404(
        RoomPost.objects.select_related(
            'roomid',
            'userid',
            'roomid__categoryid',
            'priorityid'
        ),
        roompostid=clean_id
    )

    # Strip khoảng trắng thừa
    post.roompostid = post.roompostid.strip()

    # ==================== 2. TĂNG LƯỢT XEM ====================
    if hasattr(post, 'viewcount'):
        post.viewcount = (post.viewcount or 0) + 1
        post.save(update_fields=['viewcount'])

    # ==================== 3. LỊCH SỬ XEM (nếu user đã đăng nhập) ====================
    user_id = request.session.get('user_id')
    if user_id:
        user_obj = Users.objects.filter(userid=str(user_id).strip()).first()
        if user_obj:
            # Xóa lịch sử cũ
            ViewHistory.objects.filter(userid=user_obj, roompostid=post).delete()

            # Tạo lịch sử mới
            ViewHistory.objects.create(
                viewid=str(uuid.uuid4())[:10].upper(),
                userid=user_obj,
                roompostid=post,
                viewedat=timezone.now(),
                actiontype='View'
            )

    # ==================== 4. LẤY ẢNH ====================
    images = Images.objects.filter(roomid=post.roomid).order_by('imageid')

    # ==================== 5. TIN ĐĂNG LIÊN QUAN ====================
    related_posts = RoomPost.objects.filter(
        roomid__district=post.roomid.district,
        status=1
    ).select_related('roomid', 'userid', 'priorityid') \
                        .exclude(roompostid=clean_id)[:5]

    # Strip cho tin liên quan
    for r in related_posts:
        r.roompostid = r.roompostid.strip()

    # ==================== 6. TRẢ VỀ TEMPLATE ====================
    context = {
        'room_post': post,
        'images': images,
        'related_posts': related_posts,
    }

    return render(request, 'room_detail.html', context)


# ====================== AUTH (ĐĂNG NHẬP/ĐĂNG KÝ) ======================
def login_view(request):
    if request.method == 'POST':
        phone = request.POST.get('username')
        password = request.POST.get('password')

        # Sửa Model: Users
        user = Users.objects.filter(phone=phone, password=password).first()

        if user:
            request.session['user_id'] = user.userid
            request.session['user_name'] = user.fullname
            request.session['user_role'] = user.role
            request.session['user_avatar'] = user.avatar or f"https://i.pravatar.cc/48?u={user.userid}"

            messages.success(request, f"Chào mừng {user.fullname} đã quay trở lại!")
            return redirect('home')
        else:
            messages.error(request, "Số điện thoại hoặc mật khẩu không đúng!")

    return render(request, 'auth/login.html')


def register_view(request):
    if request.method == 'POST':
        fullname = request.POST.get('fullname')
        phone = request.POST.get('username')
        password = request.POST.get('password')
        role = request.POST.get('role', 'Seeker')

        # Sửa Model: Users
        if Users.objects.filter(phone=phone).exists():
            messages.error(request, "Số điện thoại này đã được đăng ký!")
            return render(request, 'auth/register.html')

        last_user = Users.objects.all().order_by('userid').last()
        if last_user and last_user.userid.startswith('U'):
            try:
                last_id_num = int(last_user.userid[1:])
                new_id = f"U{str(last_id_num + 1).zfill(3)}"
            except ValueError:
                new_id = f"U{uuid.uuid4().hex[:5].upper()}"
        else:
            new_id = "U001"

        try:
            Users.objects.create(
                userid=new_id,
                username=phone,
                fullname=fullname,
                phone=phone,
                password=password,
                role=role,
                createat=timezone.now(),  # Khớp với createat trong model
                status=1
            )
            messages.success(request, "Đăng ký thành công! Vui lòng đăng nhập.")
            return redirect('login')
        except Exception as e:
            messages.error(request, f"Lỗi hệ thống: {e}")

    return render(request, 'auth/register.html')


def logout_view(request):
    request.session.flush()
    messages.success(request, "Bạn đã đăng xuất thành công!")
    return redirect('home')


# ====================== QUẢN LÝ TIN ĐĂNG ======================
@login_required_custom
def management_posts(request):
    user_id = request.session.get('user_id')

    # Dùng prefetch_related('roomid__images_set') vì tên model là Images
    all_posts = RoomPost.objects.filter(
        userid__userid=user_id
    ).select_related('roomid', 'priorityid').prefetch_related('roomid__images_set').order_by('-timestart')

    current_tab = request.GET.get('tab', 'displaying')
    status_map = {
        'expired': 0, 'displaying': 1, 'pending': 2,
        'rejected': 3, 'draft': 4, 'waiting': 5
    }

    posts = all_posts.filter(status=status_map.get(current_tab, 1))

    paginator = Paginator(posts, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)



    context = {
        'posts': page_obj,
        'current_tab': current_tab,
        'displaying_count': all_posts.filter(status=1).count(),
        'expired_count': all_posts.filter(status=0).count(),
        'rejected_count': all_posts.filter(status=3).count(),
        'pending_count': all_posts.filter(status=2).count(),
        'draft_count': all_posts.filter(status=4).count(),
        'waiting_count': all_posts.filter(status=5).count(),
    }
    return render(request, 'management_posts.html', context)


# ====================== ĐĂNG TIN MỚI ======================
from django.db import transaction # Để đảm bảo trừ tin và tạo tin luôn đi cùng nhau
from datetime import timedelta
from django.utils import timezone
import uuid


@login_required_custom
def post_room(request):
    user_id = request.session.get('user_id')
    if not user_id:
        return redirect('login')

    categories = Category.objects.all().order_by('name')

    # Lấy danh sách gói tin khả dụng của user
    active_packets = UserPacket.objects.filter(
        userid_id=user_id,
        status=1,
        remainingpost__gt=0,
        enddate__gte=timezone.now()
    ).select_related('packageid')

    # Lấy độ ưu tiên mặc định
    default_priority = PostPriority.objects.all().order_by('displayorder').first()

    if request.method == 'POST':
        with transaction.atomic():
            try:
                # 1. Lấy dữ liệu từ Form
                selected_packet_id = request.POST.get('user_packet')
                category_id = request.POST.get('categoryid')
                title = request.POST.get('title')

                # Lấy tên từ hidden input (city_name, district_name...) để tránh lấy ID số
                city = request.POST.get('city_name', 'Hà Nội')
                district = request.POST.get('district_name', '')
                ward = request.POST.get('ward_name', '')
                street = request.POST.get('address')
                area = request.POST.get('area', 0)
                price = request.POST.get('price', 0)
                description = request.POST.get('description', '')

                category_obj = Category.objects.get(categoryid=category_id)
                user_obj = Users.objects.get(userid=user_id)

                # --- LOGIC KIỂM TRA GÓI TIN ---
                post_status = 1  # Mặc định là Hiển thị ngay
                post_duration = 10  # Mặc định 10 ngày nếu không có gói
                note_content = "Đăng lẻ - Chờ thanh toán"
                user_packet = None

                if selected_packet_id:
                    # Nếu có chọn gói tin
                    user_packet = UserPacket.objects.select_related('packageid').get(
                        userpacketid=selected_packet_id.strip(),
                        userid_id=user_id
                    )
                    post_duration = user_packet.packageid.durationdays
                    note_content = f"Đăng qua gói: {user_packet.packageid.packagename.strip()}"
                    post_status = 1
                else:
                    # NẾU KHÔNG CHỌN GÓI -> Chuyển sang trạng thái 2 (Cần thanh toán)
                    post_status = 2
                    note_content = "Tin chưa thanh toán - Vui lòng thanh toán lẻ"

                # --- BƯỚC 1: Tạo Room ---
                new_room_id = f"R{uuid.uuid4().hex[:7].upper()}"
                room = Room.objects.create(
                    roomid=new_room_id,
                    roomname=title[:150],
                    city=city,
                    district=district,
                    ward=ward,
                    street=street,
                    area=float(area),
                    description=description,
                    status=1,
                    userid=user_obj,
                    categoryid=category_obj,
                    createat=timezone.now()
                )

                # --- BƯỚC 2: Tạo RoomPost ---
                new_post_id = f"POST{uuid.uuid4().hex[:6].upper()}"
                RoomPost.objects.create(
                    roompostid=new_post_id,
                    userid=user_obj,
                    roomid=room,
                    title=title,
                    description=description,
                    price=price,
                    timestart=timezone.now(),
                    timestop=timezone.now() + timedelta(days=post_duration),
                    status=post_status,  # <--- Gán trạng thái linh hoạt
                    priorityid=default_priority,
                    note=note_content
                )

                # --- BƯỚC 3: Trừ lượt đăng (Chỉ thực hiện nếu có dùng gói) ---
                if user_packet:
                    user_packet.remainingpost -= 1
                    user_packet.save()

                # --- BƯỚC 4: Xử lý Ảnh ---
                images = request.FILES.getlist('images')
                for img in images:
                    from django.core.files.storage import default_storage
                    # Lưu ảnh vào thư mục media/rooms/
                    file_name = default_storage.save(f'rooms/{new_room_id}_{img.name}', img)
                    file_url = default_storage.url(file_name)
                    Images.objects.create(
                        imageid=f"I{uuid.uuid4().hex[:9].upper()}",
                        imageurl=file_url,
                        roomid=room
                    )

                # --- BƯỚC 5: Redirect dựa trên trạng thái ---
                if post_status == 2:
                    messages.info(request, "Tin đã được lưu! Vui lòng thanh toán để tin được hiển thị.")
                    return redirect('/my-posts/?tab=pending')
                else:
                    messages.success(request, "Đăng tin thành công!")
                    return redirect('/my-posts/?tab=displaying')

            except Exception as e:
                # Print ra console để Bích dễ debug khi có lỗi
                print(f"Error in post_room: {e}")
                messages.error(request, f"Có lỗi xảy ra: {str(e)}")

    # Trong đoạn xử lý post_room sau khi đã tạo xong Room:
    images = request.FILES.getlist('images')
    for img in images:
        # 1. Lưu file vào thư mục media
        file_name = default_storage.save(f'rooms/{new_room_id}_{img.name}', img)
        file_url = default_storage.url(file_name)

        # 2. Lưu vào bảng Images (Không cần quan tâm cái nào là avatar ở đây)
        Images.objects.create(
            imageid=f"I{uuid.uuid4().hex[:9].upper()}",
            imageurl=file_url,
            roomid=room
        )

    return render(request, 'post_room.html', {
        'categories': categories,
        'active_packets': active_packets
    })

# ====================== DỊCH VỤ & THANH TOÁN ======================
def service_price(request):
    all_packets = Packet.objects.filter(status=1).order_by('-prioritylevel')
    return render(request, 'service_price.html', {'packets': all_packets})


def user_profile(request):
    user_id = request.session.get('user_id')
    if not user_id: return redirect('login')
    # Sửa Model: Users
    user_obj = get_object_or_404(Users, userid=user_id)
    return render(request, 'user_profile.html', {'user_obj': user_obj})


from django.utils import timezone
import uuid
# Thanh toán
def payment_checkout(request, package_id):
    # Làm sạch ID gói tin
    package = get_object_or_404(Packet, packageid=package_id.strip())
    session_user_id = request.session.get('user_id')

    if request.method == 'POST':
        if not session_user_id:
            messages.error(request, "Vui lòng đăng nhập!")
            return redirect('login')

        note = request.POST.get('note', '')

        # Gán mặc định phương thức Chuyển khoản là PT001
        DEFAULT_PAYMENT_TYPE = 'PT001'

        try:
            # Tạo ID mới cho các bảng
            new_up_id = "UP" + uuid.uuid4().hex[:8].upper()
            new_pm_id = "PM" + uuid.uuid4().hex[:8].upper()

            # 1. Tạo bản ghi gói tin chờ duyệt
            user_packet = UserPacket.objects.create(
                userpacketid=new_up_id,
                remainingpost=0,
                startdate=timezone.now(),
                enddate=timezone.now(),
                status=0,
                userid_id=session_user_id,
                packageid=package
            )

            # 2. Tạo bản ghi thanh toán chờ duyệt với PT001
            Payments.objects.create(
                paymentid=new_pm_id,
                userid_id=session_user_id,
                paymenttypeid_id=DEFAULT_PAYMENT_TYPE, # Lưu mặc định PT001
                userpacketid=user_packet,
                amount=package.price,
                paymentdate=timezone.now(),
                status=0,
                note=note
            )

            messages.success(request, "Gửi yêu cầu thành công! Admin sẽ duyệt trong giây lát.")
            return redirect('payment_history')

        except Exception as e:
            print(f"DEBUG ERROR: {e}")
            messages.error(request, f"Lỗi hệ thống: {e}")

    return render(request, 'payment_checkout.html', {
        'package': package,
        'current_date': timezone.now(),
    })


# Lịch sử mua gói tin
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages


def payment_history(request):
    session_user_id = request.session.get('user_id')
    if not session_user_id:
        return redirect('login')

    # Lấy dữ liệu
    payments_queryset = Payments.objects.filter(userid_id=session_user_id).select_related(
        'paymenttypeid',
        'userpacketid__packageid'
    ).order_by('-paymentdate')

    # Tạo một list mới đã được xử lý strip() cho các trường cần thiết
    history = []
    for p in payments_queryset:
        # Gán lại giá trị đã xóa khoảng trắng vào các thuộc tính tạm thời
        p.clean_id = p.paymentid.strip() if p.paymentid else ""

        # Nếu có gói tin, xử lý luôn tên gói
        if p.userpacketid and p.userpacketid.packageid:
            p.package_name = p.userpacketid.packageid.packagename.strip()
        else:
            p.package_name = "N/A"

        history.append(p)

    return render(request, 'payment_history.html', {'history': history})

# Gói tin đã mua
from .models import UserPacket
def my_packages(request):
    # 1. Lấy ID người dùng từ session
    session_user_id = request.session.get('user_id')

    if not session_user_id:
        messages.info(request, "Vui lòng đăng nhập để xem gói tin của bạn.")
        return redirect('login')

    # 2. Truy vấn danh sách gói tin (Nối bảng PACKET để lấy tên gói)
    # Dùng userid_id vì trong model UserPacket, userid là ForeignKey
    packets_queryset = UserPacket.objects.filter(
        userid_id=session_user_id
    ).select_related('packageid').order_by('-startdate')

    # 3. Làm sạch dữ liệu (Xử lý lỗi khoảng trắng CHAR từ SQL Server)
    user_packets = []
    now = timezone.now()

    for p in packets_queryset:
        # Xóa khoảng trắng cho các ID và Tên
        p.clean_id = p.userpacketid.strip() if p.userpacketid else ""

        if p.packageid:
            p.pack_name = p.packageid.packagename.strip()
        else:
            p.pack_name = "Gói không xác định"

        # Logic kiểm tra trạng thái thực tế
        # Nếu Status trong DB = 1 và chưa quá hạn thì là 'Đang hoạt động'
        if p.status == 1 and p.enddate > now:
            p.is_active = True
            p.status_label = "Đang hoạt động"
        else:
            p.is_active = False
            p.status_label = "Hết hạn/Tạm khóa"

        user_packets.append(p)

    return render(request, 'my_packages.html', {'user_packets': user_packets})


from django.db import transaction


def room_post_payment(request, post_id):
    # 1. Lấy bài đăng cần thanh toán
    post = get_object_or_404(RoomPost, roompostid=post_id.strip())

    # 2. Lấy danh sách các loại hình để hiển thị lên form
    payment_types = PaymentType.objects.all()
    priorities = PostPriority.objects.all().order_by('displayorder')

    if request.method == 'POST':
        # Lấy dữ liệu từ Form gửi lên
        selected_priority_id = request.POST.get('priority_type')
        selected_pay_type_id = request.POST.get('payment_type')
        note_content = request.POST.get('note', '')

        with transaction.atomic():  # Đảm bảo tính nhất quán dữ liệu
            try:
                # Lấy đối tượng Priority và PaymentType tương ứng
                priority_obj = get_object_or_404(PostPriority, priorityid=selected_priority_id)
                pay_type_obj = get_object_or_404(PaymentType, paymenttypeid=selected_pay_type_id)

                # 3. Tạo bản ghi thanh toán (Payments)
                # Lấy số tiền thực tế từ bảng Priority đã chọn
                payment_amount = priority_obj.price

                Payments.objects.create(
                    paymentid=f"PAY{uuid.uuid4().hex[:7].upper()}",
                    userid=post.userid,
                    paymenttypeid=pay_type_obj,
                    roompostid=post,
                    userpacketid=None,  # Thanh toán lẻ nên packet là None
                    amount=payment_amount,
                    paymentdate=timezone.now(),
                    status=1,  # Giả sử thanh toán thành công ngay
                    note=f"{note_content} | Gói: {priority_obj.priorityname}".strip(' | ')
                )

                # 4. Cập nhật thông tin bài đăng
                post.priorityid = priority_obj
                post.price = payment_amount  # Cập nhật lại giá tiền thực tế của tin
                post.status = 1  # Chuyển sang "Đang hiển thị"
                post.save()

                messages.success(request, f"Thanh toán thành công gói {priority_obj.priorityname}!")
                return redirect('management_posts')

            except Exception as e:
                print(f"Lỗi thanh toán: {e}")
                messages.error(request, f"Có lỗi xảy ra trong quá trình thanh toán: {e}")

    return render(request, 'room_post_payment.html', {
        'post': post,
        'payment_types': payment_types,
        'priorities': priorities  # <--- Cực kỳ quan trọng để hiển thị 3 mức giá
    })

from django.db.models import Max

def view_history(request):
    user_id = request.session.get('user_id')
    if not user_id:
        return redirect('login')

    # 1. Lấy danh sách lịch sử xem tin (loại 'View')
    latest_view_ids = ViewHistory.objects.filter(userid=user_id.strip(), actiontype='View') \
        .values('roompostid') \
        .annotate(latest_view=Max('viewedat')) \
        .values_list('latest_view', flat=True)

    history_qs = ViewHistory.objects.filter(viewedat__in=latest_view_ids) \
        .select_related('roompostid', 'roompostid__roomid') \
        .order_by('-viewedat')

    # 2. Lấy danh sách ID các bài đăng mà user này ĐÃ LƯU (loại 'Save')
    saved_post_ids = ViewHistory.objects.filter(
        userid__userid=user_id.strip(),
        actiontype='Save'
    ).values_list('roompostid', flat=True)

    paginator = Paginator(history_qs, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    return render(request, 'view_history.html', {
        'history_list': page_obj,
        'saved_post_ids': saved_post_ids # Gửi list này ra để kiểm tra nút tim
    })


# Hàm xử lý bấm nút Tim (Lưu/Hủy lưu) sử dụng bảng ViewHistory
@login_required_custom
def toggle_save_post(request, post_id):
    user_id = request.session.get('user_id')
    post = get_object_or_404(RoomPost, roompostid=post_id)
    user_obj = Users.objects.get(userid=user_id.strip())

    # Tìm bản ghi có actiontype là 'Save'
    saved_item = ViewHistory.objects.filter(
        userid=user_obj,
        roompostid=post,
        actiontype='Save'
    )

    if saved_item.exists():
        saved_item.delete()
        is_saved = False
    else:
        ViewHistory.objects.create(
            viewid=str(uuid.uuid4())[:10].upper(),
            userid=user_obj,
            roompostid=post,
            viewedat=timezone.now(),
            actiontype='Save'  # Đánh dấu đây là tin đã lưu
        )
        is_saved = True

    return JsonResponse({'is_saved': is_saved})


# Hàm hiển thị trang danh sách Tin đã lưu
@login_required_custom
def saved_posts_list(request):
    user_id = request.session.get('user_id')
    saved_qs = Favorites.objects.filter(
        userid__userid=user_id.strip()
    ).select_related('roompostid', 'roompostid__roomid', 'roompostid__userid').order_by('-savedat')

    # Xử lý làm sạch dữ liệu tại đây
    for item in saved_qs:
        # Xóa khoảng trắng cho ID bài đăng
        item.roompostid.clean_id = item.roompostid.roompostid.strip()
        # Xóa khoảng trắng cho Quận/Huyện để hiển thị đẹp
        if item.roompostid.roomid.district:
            item.roompostid.roomid.district = item.roompostid.roomid.district.strip()

    paginator = Paginator(saved_qs, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    return render(request, 'saved_posts.html', {'saved_list': page_obj})
@login_required_custom
def favorite_posts_list(request):
    user_id = request.session.get('user_id')

    # Lọc các bài đăng mà User đã nhấn "Favorite"
    # Dùng select_related để lấy luôn thông tin bài đăng và phòng cho nhanh
    favorite_qs = ViewHistory.objects.filter(
        userid__userid=user_id.strip(),
        actiontype='Favorite'  # Hoặc 'Save' tùy Bích đặt ở nút bấm
    ).select_related('roompostid', 'roompostid__roomid').order_by('-viewedat')

    # Phân trang (ví dụ 6 tin mỗi trang)
    paginator = Paginator(favorite_qs, 6)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    return render(request, 'favorite_posts.html', {'favorite_list': page_obj})

#Tin yêu thích
import json
from django.http import JsonResponse
from .models import Favorites, RoomPost, Users
from django.utils import timezone
import uuid


def toggle_favorite(request, post_id):  # Thêm post_id vào tham số để khớp với URL GET
    user_id = request.session.get('user_id')
    if not user_id:
        return JsonResponse({'status': 'not_logged_in'}, status=401)

    try:
        # Làm sạch ID
        clean_post_id = str(post_id).strip()
        user_obj = Users.objects.get(userid=user_id.strip())
        post_obj = RoomPost.objects.get(roompostid=clean_post_id)

        # Kiểm tra xem tin này đã tồn tại trong Favorites chưa
        existing_fav = Favorites.objects.filter(userid=user_obj, roompostid=post_obj).first()

        if existing_fav:
            existing_fav.delete()
            return JsonResponse({'is_saved': False})  # Trả về is_saved để khớp với JS ở home
        else:
            Favorites.objects.create(
                favoriteid=str(uuid.uuid4())[:10].upper(),
                userid=user_obj,
                roompostid=post_obj,
                savedat=timezone.now()
            )
            return JsonResponse({'is_saved': True})

    except Exception as e:
        return JsonResponse({'error': str(e)}, status=400)


###########################admin
#1. Thống kê gói tin
from django.db.models import Sum, Count
from django.utils import timezone
from .models import Payments
from datetime import datetime

def admin_packet_report(request):
    # 1. Lấy ngày bắt đầu và kết thúc từ Form lọc
    start_date_str = request.GET.get('start_date')
    end_date_str = request.GET.get('end_date')

    # Mặc định nếu không chọn thì lấy trong 30 ngày gần nhất
    if start_date_str and end_date_str:
        start_date = datetime.strptime(start_date_str, '%Y-%m-%d')
        end_date = datetime.strptime(end_date_str, '%Y-%m-%d').replace(hour=23, minute=59)
    else:
        end_date = timezone.now()
        start_date = end_date - timezone.timedelta(days=30)

    # 2. Truy vấn dữ liệu: Chỉ lấy các giao dịch Thành công (Status=1)
    # Thống kê theo tên gói tin
    report_data = Payments.objects.filter(
        status=1,
        paymentdate__range=[start_date, end_date]
    ).values('userpacketid__packageid__packagename').annotate(
        total_quantity=Count('paymentid'),
        total_revenue=Sum('amount')
    ).order_by('-total_revenue')

    # Tính tổng cộng doanh thu
    grand_total = report_data.aggregate(Sum('total_revenue'))['total_revenue__sum'] or 0

    context = {
        'report_data': report_data,
        'grand_total': grand_total,
        'start_date': start_date.strftime('%Y-%m-%d') if isinstance(start_date, datetime) else start_date,
        'end_date': end_date.strftime('%Y-%m-%d') if isinstance(end_date, datetime) else end_date,
        'title': 'Báo cáo doanh thu gói tin'
    }
    return render(request, 'admin/packet_report.html', context)

# 2. Thống kê tin đăng (Đã chuyển sang RoomPost)
from django.db.models import Count
from django.db.models.functions import TruncDate
from datetime import datetime
from django.utils import timezone

def admin_post_report(request):
    # Lấy khoảng thời gian lọc
    start_date_str = request.GET.get('start_date')
    end_date_str = request.GET.get('end_date')

    if start_date_str and end_date_str:
        start_date = datetime.strptime(start_date_str, '%Y-%m-%d')
        end_date = datetime.strptime(end_date_str, '%Y-%m-%d').replace(hour=23, minute=59, second=59)
    else:
        end_date = timezone.now()
        start_date = end_date - timezone.timedelta(days=30)

    # Thống kê con số tổng quát dựa trên RoomPost
    # 1. Tổng số bài đăng trong khoảng thời gian
    total_posts = RoomPost.objects.filter(timestart__range=[start_date, end_date]).count()
    # 2. Bài đăng đang hiển thị
    active_posts = RoomPost.objects.filter(status=1, timestart__range=[start_date, end_date]).count()
    # 3. Bài đăng chờ duyệt
    pending_posts = RoomPost.objects.filter(status=2, timestart__range=[start_date, end_date]).count()

    # 1. Thống kê theo Danh mục (Category) - Lấy qua bài đăng
    # Chú ý: Truy cập ngược từ RoomPost -> Room -> Category
    category_stats = RoomPost.objects.filter(
        timestart__range=[start_date, end_date]
    ).values('roomid__categoryid__name').annotate(count=Count('roompostid')).order_by('-count')

    # 2. Thống kê theo Trạng thái (Giữ nguyên vì đã dùng RoomPost)
    status_stats = RoomPost.objects.filter(
        timestart__range=[start_date, end_date]
    ).values('status').annotate(count=Count('roompostid'))

    # 3. Thống kê tăng trưởng theo ngày (Dùng timestart của RoomPost)
    growth_stats = RoomPost.objects.filter(
        timestart__range=[start_date, end_date]
    ).annotate(date=TruncDate('timestart')).values('date').annotate(count=Count('roompostid')).order_by('date')

    context = {
        'total_rooms': total_posts, # Đổi tên hiển thị cho đúng ý nghĩa là Tổng số tin
        'active_posts': active_posts,
        'pending_posts': pending_posts,
        'category_stats': category_stats,
        'status_stats': status_stats,
        'growth_stats': growth_stats,
        'start_date': start_date.strftime('%Y-%m-%d'),
        'end_date': end_date.strftime('%Y-%m-%d'),
        'title': 'Thống kê Tin đăng (RoomPost)'
    }
    return render(request, 'admin/post_report.html', context)

#3. Thống kê giao dịch
from django.db.models import Sum, Q
from django.utils import timezone
from datetime import datetime
from .models import Payments  # Đảm bảo đã import model


def admin_transaction_report(request):
    # 1. Lấy tham số từ form
    search_query = request.GET.get('search', '').strip()
    start_date_str = request.GET.get('start_date')
    end_date_str = request.GET.get('end_date')

    # 2. Xử lý logic ngày tháng
    if start_date_str and end_date_str:
        try:
            start_date = datetime.strptime(start_date_str, '%Y-%m-%d')
            # End date lấy đến cuối ngày (23:59:59)
            end_date = datetime.strptime(end_date_str, '%Y-%m-%d').replace(hour=23, minute=59, second=59)
        except ValueError:
            # Nếu định dạng ngày sai, quay về mặc định 30 ngày
            end_date = timezone.now()
            start_date = end_date - timezone.timedelta(days=30)
    else:
        # Mặc định lấy 30 ngày gần nhất
        end_date = timezone.now()
        start_date = end_date - timezone.timedelta(days=30)

    # 3. Truy vấn danh sách giao dịch (Dùng select_related để tối ưu)
    transactions = Payments.objects.select_related('userid', 'userpacketid__packageid').all()

    # 4. Lọc theo ngày
    transactions = transactions.filter(paymentdate__range=[start_date, end_date])

    # 5. Lọc theo từ khóa tìm kiếm (Nếu có)
    if search_query:
        transactions = transactions.filter(
            Q(userid__fullname__icontains=search_query) |
            Q(userid__phone__icontains=search_query) |
            Q(paymentid__icontains=search_query)
        )

    # 6. Tính toán tổng doanh thu của danh sách ĐÃ LỌC (Chỉ tính status=1)
    total_revenue = transactions.filter(status=1).aggregate(Sum('amount'))['amount__sum'] or 0

    # 7. Sắp xếp mới nhất lên đầu
    transactions = transactions.order_by('-paymentdate')

    # 8. Đưa dữ liệu ra Context
    context = {
        'transactions': transactions,
        'total_revenue': total_revenue,
        'search_query': search_query,
        'start_date': start_date.strftime('%Y-%m-%d'),
        'end_date': end_date.strftime('%Y-%m-%d'),
        'title': 'Thống kê giao dịch'
    }

    return render(request, 'admin/transaction_report.html', context)


