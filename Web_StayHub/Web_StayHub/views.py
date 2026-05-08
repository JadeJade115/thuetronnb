
from datetime import timedelta
from django.shortcuts import render, get_object_or_404, redirect
from django.urls import reverse
from django.db.models import Q
from django.core.paginator import Paginator
from django.utils import timezone
from django.contrib import messages
# Đã sửa tên Model: Images, Payments, Users
from .models import (Room, RoomPost, Images, Category, Users, PostPriority, Packet, Payments, PaymentType, ViewHistory, UserPacket, Report, Contact, Blog)
from django.db.models import Count, Sum, Q
from django.db.models.functions import TruncDate
from django.apps import apps
from django.forms import modelform_factory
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

def admin_required_custom(view_func):
    def wrapper_func(request, *args, **kwargs):
        # 1. Kiểm tra session tùy chỉnh (Users model)
        is_custom_admin = request.session.get('user_id') and request.session.get('user_role') == 'Admin'
        # 2. Kiểm tra Django Auth mặc định (Superuser/Staff)
        is_django_admin = request.user.is_authenticated and request.user.is_staff
        
        if not (is_custom_admin or is_django_admin):
            messages.error(request, "Bạn không có quyền truy cập trang Quản trị!")
            return redirect('login')
        return view_func(request, *args, **kwargs)
    return wrapper_func


# ====================== TRANG CHỦ ======================
def home(request, category_id=None):
    # 1. Lấy params từ GET
    query = request.GET.get('q', '')
    city_name = request.GET.get('city', '')
    district_name = request.GET.get('district', '')
    ward_name = request.GET.get('ward', '')
    price_range = request.GET.get('price', '')
    area_range = request.GET.get('area', '')
    sort_by = request.GET.get('sort', 'recommend')

    categories = Category.objects.all()
    selected_cate = (category_id or request.GET.get('category', '')).strip()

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
            Q(roomid__city__icontains=query) |
            Q(roomid__ward__icontains=query) |
            Q(roomid__street__icontains=query) |
            Q(roomid__categoryid__name__icontains=query) |
            Q(roomid__roomname__icontains=query)
        )

    if selected_cate:
        room_posts = room_posts.filter(roomid__categoryid=selected_cate.strip())

    if city_name:
        room_posts = room_posts.filter(roomid__city__icontains=city_name)

    if district_name:
        room_posts = room_posts.filter(roomid__district__icontains=district_name)

    if ward_name:
        room_posts = room_posts.filter(roomid__ward__icontains=ward_name)

    if price_range and '-' in price_range:
        try:
            p_min, p_max = price_range.split('-')
            # Chuyển đổi từ "triệu" sang đơn vị thật (ví dụ 2 -> 2.000.000)
            room_posts = room_posts.filter(price__gte=float(p_min)*1000000, price__lte=float(p_max)*1000000)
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
    elif sort_by == 'agent':
        # Loại bỏ Owner thì còn lại là Môi giới/Agent
        room_posts = room_posts.exclude(userid__role__icontains='Owner').order_by('-timestart')
    else:
        # Mặc định: Sắp xếp theo thứ tự hiển thị của gói tin, sau đó mới đến ngày đăng
        room_posts = room_posts.order_by('priorityid__displayorder', '-timestart')

    # 5. Xử lý dữ liệu hiển thị (Tiền tệ, Ảnh collage, Package ID)
    for post in room_posts:
        # Định dạng lại tiền thành triệu/tháng (ví dụ 3500000.0 -> 3.5)
        post.price_display = float(post.price) / 1000000

        # --- LOGIC XÁC ĐỊNH MÀU SẮC TIÊU ĐỀ (PKG_CODE) ---
        # Ưu tiên lấy từ Gói tin trước, nếu không có thì lấy từ Độ ưu tiên (Dành cho tin lẻ)
        priority_code = post.priorityid.priorityid.strip() if post.priorityid else 'P05'
        
        if post.userpacketid and post.userpacketid.packageid:
            post.pkg_code = post.userpacketid.packageid.packageid.strip()
        else:
            # Bản đồ ánh xạ từ Độ ưu tiên sang Mã màu (5 cấp độ chuẩn)
            mapping = {
                'P01': 'PK_VIPNB', # VIP Nổi bật -> Đỏ
                'P02': 'PK_VIP1',  # VIP 1 -> Hồng
                'P03': 'PK_VIP2',  # VIP 2 -> Cam
                'P04': 'PK_VIP3',  # VIP 3 -> Xanh dương
                'P05': 'PK_FREE',  # Thường -> Đen
            }
            post.pkg_code = mapping.get(priority_code, 'PK_FREE')

        # Xử lý lấy up to 3 ảnh cho Collage (Dùng cho tất cả các tin nếu có nhiều ảnh)
        post.collage_images = list(post.roomid.images_set.all()[:3])
        post.image_count = post.roomid.images_set.count()

    # 6. Phân trang (Sử dụng room_posts đã được xử lý ở trên)
    paginator = Paginator(room_posts, 5)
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

    # 8. Tin mới đăng cho Sidebar (Lấy 6 tin mới nhất)
    new_posts_sidebar = RoomPost.objects.filter(status=1).select_related('roomid', 'priorityid', 'userpacketid__packageid').order_by('-timestart')[:6]
    for p in new_posts_sidebar:
        p.clean_id = p.roompostid.strip()
        p.price_display = float(p.price) / 1000000
        # Gán mã gói để tô màu sidebar (Kiểm tra cả gói và độ ưu tiên)
        p_code = p.priorityid.priorityid.strip() if p.priorityid else 'P05'
        if p.userpacketid and p.userpacketid.packageid:
            p.pkg_code = p.userpacketid.packageid.packageid.strip()
        else:
            mapping = {
                'P01': 'PK_VIPNB', 'P02': 'PK_VIP1', 'P03': 'PK_VIP2', 'P04': 'PK_VIP3', 'P05': 'PK_FREE',
            }
            p.pkg_code = mapping.get(p_code, 'PK_FREE')

    # 9. Thống kê & Danh sách thành phố có tin (Mới thêm theo yêu cầu)
    total_active_posts = RoomPost.objects.filter(status=1).count()
    
    # Lấy danh sách thành phố duy nhất có tin đang hoạt động
    raw_cities = Room.objects.filter(roompost__status=1).values_list('city', flat=True).distinct()
    available_cities = sorted(list(set(c.strip() for c in raw_cities if c)))

    # 10. Trả về kết quả
    return render(request, 'home.html', {
        'posts': page_obj,
        'new_posts_sidebar': new_posts_sidebar,
        'list_favorite_ids': list_favorite_ids,
        'categories': categories,
        'sort_by': sort_by,
        'selected_city': city_name,
        'current_cate_id': selected_cate,
        'query': query,
        'total_active_posts': total_active_posts,
        'available_cities': available_cities,
        'latest_blogs': Blog.objects.filter(status=1).order_by('-createat')[:3],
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

    # ==================== 1.5 KIỂM TRA QUYỀN TRUY CẬP ====================
    # Nếu tin KHÔNG phải Đang hiển thị (status != 1)
    # Thì chỉ có Người đăng hoặc Admin mới được xem
    user_id = request.session.get('user_id')
    is_admin = request.session.get('is_admin', False) or request.user.is_staff
    
    if post.status != 1:
        if not user_id and not is_admin:
            messages.warning(request, "Tin này hiện không khả dụng.")
            return redirect('home')
        
        # Nếu đã đăng nhập, kiểm tra xem có phải chủ tin không
        is_owner = (str(user_id).strip() == post.userid.userid.strip())
        if not is_owner and not is_admin:
            messages.warning(request, "Bạn không có quyền xem tin này.")
            return redirect('home')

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

    # ==================== 5.5 KIỂM TRA ĐÃ LƯU TIN CHƯA ====================
    is_saved = False
    if user_id:
        is_saved = Favorites.objects.filter(
            userid__userid=str(user_id).strip(),
            roompostid=post
        ).exists()

    # ==================== 6. TRẢ VỀ TEMPLATE ====================
    # --- LOGIC XÁC ĐỊNH MÀU SẮC ---
    p_code = post.priorityid.priorityid.strip() if post.priorityid else 'P05'
    if post.userpacketid and post.userpacketid.packageid:
        post.pkg_code = post.userpacketid.packageid.packageid.strip()
    else:
        mapping = {
            'P01': 'PK_VIPNB', 'P02': 'PK_VIP1', 'P03': 'PK_VIP2', 'P04': 'PK_VIP3', 'P05': 'PK_FREE',
        }
        post.pkg_code = mapping.get(p_code, 'PK_FREE')

    # ==================== 5.6 TIN NỔI BẬT (VIP) ====================
    featured_posts = RoomPost.objects.filter(
        status=1
    ).exclude(roompostid=clean_id).select_related('roomid', 'priorityid', 'userpacketid__packageid') \
    .order_by('priorityid__displayorder', '-timestart')[:4]
    
    for f in featured_posts:
        f.roompostid = f.roompostid.strip()

    context = {
        'room_post': post,
        'images': images,
        'related_posts': related_posts,
        'featured_posts': featured_posts,
        'is_saved': is_saved,
    }

    return render(request, 'room_detail.html', context)


# ====================== AUTH (ĐĂNG NHẬP/ĐĂNG KÝ) ======================
def login_view(request):
    if request.method == 'POST':
        phone = request.POST.get('username')
        password = request.POST.get('password')

        # Cho phép đăng nhập bằng cả Username hoặc Phone
        user = Users.objects.filter(
            Q(username=phone) | Q(phone=phone),
            password=password
        ).first()

        if user:
            request.session['user_id'] = user.userid
            request.session['user_name'] = user.fullname
            request.session['user_role'] = user.role
            request.session['user_avatar'] = user.avatar or f"https://i.pravatar.cc/48?u={user.userid}"

            messages.success(request, f"Chào mừng {user.fullname} đã quay trở lại!")
            
            # Nếu là Admin thì nhảy vào giao diện Dashboard mới luôn
            if user.role == 'Admin':
                return redirect('admin_dashboard')
                
            return redirect('home')
        else:
            messages.error(request, "Số điện thoại hoặc mật khẩu không đúng!")

    return render(request, 'auth/login.html')


def register_view(request):
    if request.method == 'POST':
        fullname = request.POST.get('fullname', '').strip()
        phone = request.POST.get('phone', '').strip()
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        confirm_password = request.POST.get('confirm_password', '')
        role = request.POST.get('role', 'Seeker')

        # --- VALIDATION ---
        error = False
        if not fullname or not phone or not username or not password:
            messages.error(request, "Vui lòng điền đầy đủ thông tin!")
            error = True
        elif password != confirm_password:
            messages.error(request, "Mật khẩu xác nhận không khớp!")
            error = True
        elif not phone.isdigit() or len(phone) != 10:
            messages.error(request, "Số điện thoại phải có đúng 10 chữ số!")
            error = True
        elif Users.objects.filter(username=username).exists():
            messages.error(request, "Tên đăng nhập này đã tồn tại!")
            error = True
        elif Users.objects.filter(phone=phone).exists():
            messages.error(request, "Số điện thoại này đã được đăng ký!")
            error = True

        if error:
            return render(request, 'auth/register.html')

        # --- ID GENERATION ---
        last_user = Users.objects.all().order_by('userid').last()
        if last_user and last_user.userid.startswith('U'):
            try:
                # Lấy phần số sau chữ 'U'
                last_id_num = int(last_user.userid[1:])
                new_id = f"U{str(last_id_num + 1).zfill(3)}"
            except ValueError:
                new_id = f"U{uuid.uuid4().hex[:5].upper()}"
        else:
            new_id = "U001"

        try:
            Users.objects.create(
                userid=new_id,
                username=username,
                fullname=fullname,
                phone=phone,
                password=password,
                role=role,
                createat=timezone.now(),
                status=1
            )
            messages.success(request, "Đăng ký thành công! Vui lòng đăng nhập.")
            return redirect('login')
        except Exception as e:
            messages.error(request, f"Lỗi hệ thống: {e}")

    return render(request, 'auth/register.html')


def logout_view(request):
    from django.contrib import auth
    auth.logout(request) # Thoát khỏi Django Admin
    request.session.flush() # Xóa sạch Session tùy chỉnh
    messages.success(request, "Bạn đã đăng xuất thành công!")
    return redirect('home')


# ====================== QUẢN LÝ TIN ĐĂNG ======================
@login_required_custom
def management_posts(request):
    user_id = request.session.get('user_id')
    from django.utils import timezone

    # 1. Tự động quét hết hạn cho tin của user này
    RoomPost.objects.filter(userid__userid=user_id, status=1, timestop__lt=timezone.now()).update(status=4)

    # 2. Lấy tất cả tin của user
    all_posts = RoomPost.objects.filter(
        userid__userid=user_id
    ).select_related('roomid', 'priorityid').prefetch_related('roomid__images_set').order_by('-timestart')

    current_tab = request.GET.get('tab', '1') # Mặc định là 'Đang hiển thị' (status 1)
    
    # Logic lọc theo Tab
    if current_tab == 'history':
        posts = all_posts # Lịch sử: Lấy tất cả
    else:
        try:
            status_val = int(current_tab)
            posts = all_posts.filter(status=status_val)
        except:
            posts = all_posts.filter(status=1)

    paginator = Paginator(posts, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'posts': page_obj,
        'current_tab': current_tab,
        'displaying_count': all_posts.filter(status=1).count(),
        'payment_count': all_posts.filter(status=3).count(),
        'expired_count': all_posts.filter(status=4).count(),
        'draft_count': all_posts.filter(status=5).count(),
        'hidden_count': all_posts.filter(status=0).count(),
        'history_count': all_posts.count(),
    }
    return render(request, 'management_posts.html', context)


@login_required_custom
def toggle_post_visibility(request, post_id):
    """Cho phép user ẩn/hiện tin của chính mình"""
    user_id = request.session.get('user_id')
    post = get_object_or_404(RoomPost, roompostid=post_id, userid_id=user_id)

    if post.status == 1:
        post.status = 0 # Ẩn
        messages.success(request, f"Đã ẩn tin: {post.title}")
    elif post.status == 0:
        post.status = 1 # Hiện
        messages.success(request, f"Đã hiển thị lại tin: {post.title}")
    else:
        messages.warning(request, "Trạng thái tin không hỗ trợ thao tác này.")

    post.save()
    return redirect('management_posts')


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

    # Lấy độ ưu tiên thấp nhất làm mặc định (Tin Thường)
    default_priority = PostPriority.objects.all().order_by('-displayorder').first()

    # LOGIC ĐĂNG LẠI (REPOST): Lấy dữ liệu từ tin cũ nếu có repost_id
    repost_id = request.GET.get('repost_id')
    room_data = None
    post_data = None
    if repost_id:
        try:
            post_data = RoomPost.objects.get(roompostid=repost_id, userid_id=user_id)
            room_data = post_data.roomid
        except RoomPost.DoesNotExist:
            pass

    if request.method == 'POST':
        with transaction.atomic():
            try:
                # 1. Lấy dữ liệu từ Form
                selected_packet_id = request.POST.get('user_packet')
                is_draft = request.POST.get('action') == 'draft'
                
                category_id = request.POST.get('categoryid')
                title = request.POST.get('title')
                city = request.POST.get('city_name', 'Hà Nội')
                district = request.POST.get('district_name', '')
                ward = request.POST.get('ward_name', '')
                street = request.POST.get('address')
                area = request.POST.get('area', 0)
                price = request.POST.get('price', 0)
                description = request.POST.get('description', '')

                category_obj = Category.objects.get(categoryid=category_id)
                user_obj = Users.objects.get(userid=user_id)

                # --- KIỂM TRA GIỚI HẠN 6 ẢNH ---
                images = request.FILES.getlist('images')
                if len(images) > 6:
                    messages.error(request, "Bạn chỉ được đăng tối đa 6 ảnh cho một tin!")
                    return redirect('post_room')

                # --- LOGIC TRẠNG THÁI ---
                post_status = 1  # Mặc định
                post_duration = 10 
                user_packet = None

                if is_draft:
                    post_status = 5 # Tin nháp
                    messages.success(request, "Đã lưu tin nháp thành công!")
                elif selected_packet_id:
                    # Đăng tin sử dụng Gói
                    user_packet = UserPacket.objects.select_related('packageid').get(
                        userpacketid=selected_packet_id.strip(),
                        userid_id=user_id
                    )
                    post_duration = user_packet.packageid.durationdays
                    post_status = 1 # Đang hiển thị
                    
                    # Trừ 1 tin trong gói
                    user_packet.remainingpost -= 1
                    user_packet.save()
                    
                    # Cập nhật độ ưu tiên theo 5 cấp độ mới
                    pkg_id = user_packet.packageid.packageid.strip()
                    priority_map = {
                        'PK_VIPNB': 'P01',
                        'PK_VIP1': 'P02',
                        'PK_VIP2': 'P03',
                        'PK_VIP3': 'P04',
                    }
                    p_id = priority_map.get(pkg_id, 'P05')
                    default_priority = PostPriority.objects.get(priorityid=p_id)
                    
                    messages.success(request, "Đăng tin sử dụng gói thành công!")
                else:
                    # Đăng lẻ - Chờ thanh toán
                    post_status = 3
                    messages.info(request, "Tin đã được lưu vào mục 'Cần thanh toán'.")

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
                    status=post_status,
                    priorityid=default_priority,
                    userpacketid=user_packet,  # LƯU MÃ GÓI VÀO ĐÂY
                    note=f"Gói: {user_packet.packageid.packagename if user_packet else 'Lẻ'}"
                )

                # --- BƯỚC 3: Lưu ảnh ---
                for f in images:
                    img_id = f"IMG{uuid.uuid4().hex[:7].upper()}"
                    from django.core.files.storage import FileSystemStorage
                    fs = FileSystemStorage()
                    filename = fs.save(f'rooms/{f.name}', f)
                    Images.objects.create(
                        imageid=img_id,
                        imageurl=fs.url(filename),
                        roomid=room
                    )

                return redirect('management_posts')

            except Exception as e:
                # Print ra console để Bích dễ debug khi có lỗi
                print(f"Error in post_room: {e}")
                messages.error(request, f"Có lỗi xảy ra: {str(e)}")



    return render(request, 'post_room.html', {
        'categories': categories,
        'active_packets': active_packets,
        'room': room_data,
        'post': post_data,
        'is_repost': repost_id is not None
    })

# ====================== DỊCH VỤ & THANH TOÁN ======================
def service_price(request):
    all_packets = Packet.objects.filter(status=1).order_by('-prioritylevel')
    return render(request, 'service_price.html', {'packets': all_packets})


@login_required_custom
def user_profile(request):
    user_id = request.session.get('user_id')
    user_obj = get_object_or_404(Users, userid=user_id.strip())

    if request.method == 'POST':
        email = request.POST.get('email', '').strip()
        fullname = request.POST.get('fullname', '').strip()
        phone = request.POST.get('phone', '').strip()
        address = request.POST.get('address', '').strip()

        # --- VALIDATION ---
        error = False
        if not email or not fullname or not phone:
            messages.error(request, "Vui lòng điền đầy đủ các trường bắt buộc!")
            error = True
        
        # Kiểm tra định dạng Email đơn giản
        elif "@" not in email or "." not in email:
            messages.error(request, "Email không đúng định dạng!")
            error = True
        
        # Kiểm tra Email trùng (ngoại trừ chính mình)
        elif Users.objects.filter(email=email).exclude(userid=user_obj.userid).exists():
            messages.error(request, "Email này đã được sử dụng bởi tài khoản khác!")
            error = True
        
        # Kiểm tra Số điện thoại (chỉ cho phép số, 10-15 ký tự)
        elif not phone.isdigit() or not (10 <= len(phone) <= 15):
            messages.error(request, "Số điện thoại không hợp lệ (phải là số, từ 10-15 ký tự)!")
            error = True

        if not error:
            try:
                # Cập nhật thông tin
                user_obj.email = email
                user_obj.fullname = fullname
                user_obj.phone = phone
                user_obj.address = address

                # --- XỬ LÝ AVATAR ---
                avatar_file = request.FILES.get('avatar')
                if avatar_file:
                    from django.core.files.storage import FileSystemStorage
                    fs = FileSystemStorage()
                    filename = fs.save(f'avatars/U_{user_obj.userid}_{avatar_file.name}', avatar_file)
                    user_obj.avatar = fs.url(filename)

                user_obj.save()

                # Cập nhật lại session
                request.session['full_name'] = fullname
                if user_obj.avatar:
                    request.session['user_avatar'] = user_obj.avatar
                
                messages.success(request, "Cập nhật thông tin hồ sơ thành công!")
                return redirect('user_profile')
            except Exception as e:
                messages.error(request, f"Có lỗi xảy ra: {e}")

    return render(request, 'user_profile.html', {'user_obj': user_obj})


from django.utils import timezone
import uuid
import urllib.parse
import hashlib
import hmac
from .vnpay import VNPay
# Thanh toán
from datetime import datetime
from django.utils import timezone
from django.shortcuts import render, redirect, get_object_or_404
from django.db import transaction
from django.contrib import messages
from django.conf import settings
import uuid
from .vnpay import VNPay
from .models import Packet, UserPacket, Payments  # Đảm bảo import đúng model của Bích


def payment_checkout(request, package_id):
    package = get_object_or_404(Packet, packageid=package_id.strip())
    session_user_id = request.session.get('user_id')

    if request.method == 'POST':
        if not session_user_id:
            messages.error(request, "Vui lòng đăng nhập!")
            return redirect('login')

        note = request.POST.get('note', '')
        # Bích nhớ kiểm tra mã PT001 này trong SQL Server xem có đúng ID này không nhé
        DEFAULT_PAYMENT_TYPE = 'PT001'

        try:
            with transaction.atomic():
                # 1. Tạo ID ngẫu nhiên cho bản ghi
                new_up_id = "UP" + uuid.uuid4().hex[:8].upper()
                new_pm_id = "PM" + uuid.uuid4().hex[:8].upper()

                # 2. Tạo bản ghi Gói người dùng (Chờ thanh toán)
                user_packet = UserPacket.objects.create(
                    userpacketid=new_up_id,
                    remainingpost=0,
                    startdate=timezone.now(),
                    enddate=timezone.now(),
                    status=0,
                    userid_id=session_user_id,
                    packageid=package
                )

                # 3. Tạo bản ghi Thanh toán (Chờ thanh toán)
                Payments.objects.create(
                    paymentid=new_pm_id,
                    userid_id=session_user_id,
                    paymenttypeid_id=DEFAULT_PAYMENT_TYPE,
                    userpacketid=user_packet,
                    amount=package.price,
                    paymentdate=timezone.now(),
                    status=0,
                    note=note
                )

                # --- CẤU HÌNH VNPAY (Cập nhật mã mới nhất từ Mail 03:15) ---
                # Cấu hình lấy từ Mail 03:15 của Bích
                tmn_code = 'DGKJB9GD'
                secret_key = 'QJ90HBLJJOPD0OFKEV5JXPPG9JYLZG2U'
                vnpay_url = 'https://sandbox.vnpayment.vn/paymentv2/vpcpay.html'

                vnp = VNPay()
                vnp.request_data['vnp_Version'] = '2.1.0'
                vnp.request_data['vnp_Command'] = 'pay'
                vnp.request_data['vnp_TmnCode'] = tmn_code
                vnp.request_data['vnp_Amount'] = int(package.price * 100)  # Phải nhân 100
                vnp.request_data['vnp_CurrCode'] = 'VND'
                vnp.request_data['vnp_TxnRef'] = new_pm_id
                vnp.request_data['vnp_OrderInfo'] = 'Thanh toan hoa don StayHub'
                vnp.request_data['vnp_OrderType'] = 'billpayment'
                vnp.request_data['vnp_Locale'] = 'vn'
                vnp.request_data['vnp_ReturnUrl'] = request.build_absolute_uri(reverse('payment_return'))
                vnp.request_data['vnp_IpAddr'] = '127.0.0.1'
                vnp.request_data['vnp_CreateDate'] = datetime.now().strftime('%Y%m%d%H%M%S')

                # Gọi hàm tạo URL với Secret Key mới
                payment_url = vnp.get_payment_url(vnpay_url, secret_key)
                return redirect(payment_url)

        except Exception as e:
            print(f"DEBUG ERROR: {e}")
            messages.error(request, f"Lỗi hệ thống: {e}")

    return render(request, 'payment_checkout.html', {
        'package': package,
        'current_date': timezone.now(),
    })
#Sau khi thanh toán
from django.utils import timezone
from datetime import timedelta
import hashlib
import hmac
import urllib.parse
from django.contrib import messages
from django.views.decorators.csrf import csrf_exempt

from django.views.decorators.csrf import csrf_exempt
import urllib.parse

@csrf_exempt  # Rất quan trọng để VNPay gọi được vào
def payment_return(request):
    vnp_data = request.GET.dict()
    vnp_SecureHash = vnp_data.get('vnp_SecureHash')

    # 1. Xóa hash để tính toán đối soát
    if 'vnp_SecureHash' in vnp_data:
        del vnp_data['vnp_SecureHash']
    if 'vnp_SecureHashType' in vnp_data:
        del vnp_data['vnp_SecureHashType']

    secret_key = 'QJ90HBLJJOPD0OFKEV5JXPPG9JYLZG2U'
    input_data = sorted(vnp_data.items())

    # 2. Tạo chuỗi băm đối soát chuẩn VNPay 2.1.0
    query_string = "&".join([f"{k}={urllib.parse.quote_plus(str(v))}" for k, v in input_data])
    check_hash = hmac.new(secret_key.encode(), query_string.encode(), hashlib.sha512).hexdigest()

    # 3. Kiểm tra chữ ký
    if vnp_SecureHash == check_hash:
        payment_id = vnp_data.get('vnp_TxnRef')
        try:
            payment = Payments.objects.get(paymentid=payment_id)
            if vnp_data.get('vnp_ResponseCode') == '00':
                if payment.status == 0:
                    payment.status = 1
                    payment.save()  # Logic trong models.py sẽ tự kích hoạt

                # Kiểm tra nếu là trình duyệt thì mới dùng messages và redirect
                if not request.headers.get('User-Agent') == 'vnpay-ipn':
                    messages.success(request, "Thanh toán thành công!")
                    return redirect('payment_history')

                # Nếu là VNPay gọi (IPN), trả về JSON chuẩn
                return JsonResponse({"RspCode": "00", "Message": "Confirm Success"})

            else:
                return JsonResponse({"RspCode": "01", "Message": "Payment Failed"})

        except Payments.DoesNotExist:
            return JsonResponse({"RspCode": "02", "Message": "Order not found"})
    else:
        # Nếu sai chữ ký (Lỗi 70)
        return JsonResponse({"RspCode": "97", "Message": "Invalid Signature"})

    return redirect('payment_history')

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
from django.core.paginator import Paginator


def room_post_payment(request, post_id):
    # 1. Lấy bài đăng cần thanh toán
    post = get_object_or_404(RoomPost, roompostid=post_id.strip())
    session_user_id = request.session.get('user_id')

    # 2. Lấy danh sách các loại hình để hiển thị lên form
    payment_types = PaymentType.objects.all()
    priorities = PostPriority.objects.all().order_by('displayorder')

    if request.method == 'POST':
        if not session_user_id:
            messages.error(request, "Vui lòng đăng nhập!")
            return redirect('login')

        # Lấy dữ liệu từ Form gửi lên
        selected_priority_id = request.POST.get('priority_type', '').strip()
        note_content = request.POST.get('note', '')
        DEFAULT_PAYMENT_TYPE = 'PT001' # VNPay

        # 1. Lấy thông tin mức ưu tiên và giá tiền thực tế
        priority = get_object_or_404(PostPriority, priorityid=selected_priority_id)
        amount = priority.price

        try:
            with transaction.atomic():
                # 2. Tạo ID thanh toán mới
                new_pm_id = "PM" + uuid.uuid4().hex[:8].upper()

                # 3. Tạo bản ghi thanh toán (Payments) - Tin lẻ không cần UserPacket
                Payments.objects.create(
                    paymentid=new_pm_id,
                    userid_id=session_user_id,
                    paymenttypeid_id=DEFAULT_PAYMENT_TYPE,
                    roompostid=post,
                    userpacketid=None,
                    amount=amount,
                    paymentdate=timezone.now(),
                    status=0,
                    # Lưu tag [PRIORITY:ID] để models.py có thể đọc lại sau khi thanh toán xong
                    note=f"[PRIORITY:{priority.priorityid}] Thanh toán tin lẻ: {post.roompostid} - Mức: {priority.priorityname}. {note_content}".strip()
                )

                # 4. CẤU HÌNH VNPAY
                tmn_code = 'DGKJB9GD'
                secret_key = 'QJ90HBLJJOPD0OFKEV5JXPPG9JYLZG2U'
                vnpay_url = 'https://sandbox.vnpayment.vn/paymentv2/vpcpay.html'

                vnp = VNPay()
                vnp.request_data['vnp_Version'] = '2.1.0'
                vnp.request_data['vnp_Command'] = 'pay'
                vnp.request_data['vnp_TmnCode'] = tmn_code
                vnp.request_data['vnp_Amount'] = int(amount * 100)
                vnp.request_data['vnp_CurrCode'] = 'VND'
                vnp.request_data['vnp_TxnRef'] = new_pm_id
                vnp.request_data['vnp_OrderInfo'] = f'Thanh toan tin le {post.roompostid}'
                vnp.request_data['vnp_OrderType'] = 'billpayment'
                vnp.request_data['vnp_Locale'] = 'vn'
                vnp.request_data['vnp_ReturnUrl'] = request.build_absolute_uri(reverse('payment_return'))
                vnp.request_data['vnp_IpAddr'] = '127.0.0.1'
                vnp.request_data['vnp_CreateDate'] = datetime.now().strftime('%Y%m%d%H%M%S')

                payment_url = vnp.get_payment_url(vnpay_url, secret_key)
                return redirect(payment_url)

        except Exception as e:
            print(f"ERROR room_post_payment: {e}")
            messages.error(request, f"Lỗi hệ thống khi thanh toán: {e}")

    return render(request, 'room_post_payment.html', {
        'post': post,
        'payment_types': payment_types,
        'priorities': priorities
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
from django.db.models import Count, Sum, Q
from django.db.models.functions import TruncDate
from datetime import datetime, timedelta

def admin_root_redirect(request):
    """Điều hướng thông minh: Nếu đã là Admin thì vào thẳng Dashboard, nếu chưa thì vào trang login Admin"""
    is_custom_admin = request.session.get('user_id') and request.session.get('user_role') == 'Admin'
    is_django_admin = request.user.is_authenticated and request.user.is_staff
    
    if is_custom_admin or is_django_admin:
        return redirect('admin_dashboard')
    return redirect('/admin-core/login/?next=/admin/')

@admin_required_custom
def admin_dashboard(request):
    """Trang chủ Admin Dashboard với biểu đồ doanh thu theo ngày"""
    # Mặc định lấy 7 ngày gần nhất
    end_date = timezone.now()
    start_date = end_date - timedelta(days=7)

    # 1. Thống kê nhanh
    total_users = Users.objects.count()
    total_posts = RoomPost.objects.count()
    total_revenue_all = Payments.objects.filter(status=1).aggregate(Sum('amount'))['amount__sum'] or 0
    pending_posts = RoomPost.objects.filter(status=2).count()

    # 2. Biểu đồ doanh thu theo ngày (7 ngày gần nhất)
    revenue_stats = Payments.objects.filter(
        status=1,
        paymentdate__range=[start_date, end_date]
    ).annotate(date=TruncDate('paymentdate')) \
     .values('date') \
     .annotate(daily_revenue=Sum('amount')) \
     .order_by('date')

    # 3. Biểu đồ cơ cấu danh mục
    category_stats = RoomPost.objects.values('roomid__categoryid__name') \
        .annotate(count=Count('roompostid')) \
        .order_by('-count')

    # 4. Giao dịch gần đây
    recent_transactions = Payments.objects.select_related('userid', 'userpacketid__packageid').order_by('-paymentdate')[:5]

    context = {
        'total_users': total_users,
        'total_posts': total_posts,
        'total_revenue_all': total_revenue_all,
        'pending_posts': pending_posts,
        'revenue_stats': revenue_stats,
        'category_stats': category_stats,
        'recent_transactions': recent_transactions,
        'title': 'Tổng quan hệ thống'
    }
    return render(request, 'admin/dashboard.html', context)


@admin_required_custom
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

    from django.db.models.functions import Coalesce
    from django.db.models import Value, F

    # 2. Truy vấn dữ liệu: Chỉ lấy các giao dịch Thành công (Status=1)
    # Thống kê theo tên gói tin hoặc tên Mức ưu tiên (nếu là tin lẻ)
    report_data = Payments.objects.filter(
        status=1,
        paymentdate__range=[start_date, end_date]
    ).annotate(
        service_name_ann=Coalesce(
            F('userpacketid__packageid__packagename'),
            F('roompostid__priorityid__priorityname'),
            Value('Thanh toán tin lẻ')
        )
    ).values('service_name_ann').annotate(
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

@admin_required_custom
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


@admin_required_custom
def admin_transaction_report(request):
    """Nhật ký giao dịch"""
    search_query = request.GET.get('search', '').strip()
    start_date_str = request.GET.get('start_date')
    end_date_str = request.GET.get('end_date')

    if start_date_str and end_date_str:
        start_date = datetime.strptime(start_date_str, '%Y-%m-%d')
        end_date = datetime.strptime(end_date_str, '%Y-%m-%d').replace(hour=23, minute=59, second=59)
    else:
        end_date = timezone.now()
        start_date = end_date - timedelta(days=30)

    transactions = Payments.objects.select_related('userid', 'userpacketid__packageid').all()
    transactions = transactions.filter(paymentdate__range=[start_date, end_date])

    if search_query:
        transactions = transactions.filter(
            Q(userid__fullname__icontains=search_query) |
            Q(userid__phone__icontains=search_query) |
            Q(paymentid__icontains=search_query)
        )

    total_revenue = transactions.filter(status=1).aggregate(Sum('amount'))['amount__sum'] or 0
    transactions = transactions.order_by('-paymentdate')

    paginator = Paginator(transactions, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'transactions': page_obj,
        'total_revenue': total_revenue,
        'search_query': search_query,
        'start_date': start_date.strftime('%Y-%m-%d'),
        'end_date': end_date.strftime('%Y-%m-%d'),
        'title': 'Nhật ký Giao dịch'
    }
    return render(request, 'admin/transaction_report.html', context)


def admin_revenue_report(request):
    """Thống kê doanh thu chuyên sâu"""
    start_date_str = request.GET.get('start_date')
    end_date_str = request.GET.get('end_date')

    if start_date_str and end_date_str:
        start_date = datetime.strptime(start_date_str, '%Y-%m-%d')
        end_date = datetime.strptime(end_date_str, '%Y-%m-%d').replace(hour=23, minute=59, second=59)
    else:
        end_date = timezone.now()
        start_date = end_date - timedelta(days=30)

    # Doanh thu theo gói tin
    packet_revenue = Payments.objects.filter(status=1, paymentdate__range=[start_date, end_date]) \
        .values('userpacketid__packageid__packagename') \
        .annotate(total=Sum('amount')) \
        .order_by('-total')

    # Doanh thu theo phương thức thanh toán
    method_revenue = Payments.objects.filter(status=1, paymentdate__range=[start_date, end_date]) \
        .values('paymenttypeid__name') \
        .annotate(total=Sum('amount')) \
        .order_by('-total')

    # Tổng hợp theo ngày để vẽ biểu đồ
    daily_revenue = Payments.objects.filter(status=1, paymentdate__range=[start_date, end_date]) \
        .annotate(date=TruncDate('paymentdate')) \
        .values('date') \
        .annotate(total=Sum('amount')) \
        .order_by('date')

    context = {
        'packet_revenue': packet_revenue,
        'method_revenue': method_revenue,
        'daily_revenue': daily_revenue,
        'start_date': start_date.strftime('%Y-%m-%d'),
        'end_date': end_date.strftime('%Y-%m-%d'),
        'title': 'Thống kê Doanh thu'
    }
    return render(request, 'admin/revenue_report.html', context)


    return render(request, 'admin/revenue_report.html', context)


# --- QUẢN LÝ THỰC THỂ (GIAO DIỆN MỚI) ---

def admin_user_list(request):
    """Danh sách người dùng giao diện mới"""
    search_query = request.GET.get('search', '').strip()
    users = Users.objects.all().order_by('-userid')
    
    if search_query:
        users = users.filter(
            Q(fullname__icontains=search_query) | 
            Q(phone__icontains=search_query) |
            Q(username__icontains=search_query)
        )
        
    paginator = Paginator(users, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'users': page_obj,
        'search_query': search_query,
        'title': 'Quản lý Người dùng'
    }
    return render(request, 'admin/user_list.html', context)


def admin_post_list(request):
    """Danh sách tin đăng với 6 phân loại chuyên nghiệp và Tự động quét hết hạn"""
    from django.utils import timezone
    
    # Tự động quét và cập nhật các tin đã quá hạn
    # Tìm các tin đang Hiển thị (1) nhưng đã quá thời gian kết thúc
    RoomPost.objects.filter(status=1, timestop__lt=timezone.now()).update(status=4)

    status_filter = request.GET.get('status', '1') # Mặc định là Đang hiển thị
    
    posts = RoomPost.objects.select_related('roomid', 'userid', 'priorityid', 'userpacketid__packageid').prefetch_related('roomid__images_set').all().order_by('-roompostid')
    
    # Gán mã gói để tô màu (Kiểm tra cả gói và độ ưu tiên cho tin lẻ)
    for p in posts:
        p_code = p.priorityid.priorityid.strip() if p.priorityid else 'P05'
        if p.userpacketid and p.userpacketid.packageid:
            p.pkg_code = p.userpacketid.packageid.packageid.strip()
        else:
            mapping = {
                'P01': 'PK_VIPNB', 'P02': 'PK_VIP1', 'P03': 'PK_VIP2', 'P04': 'PK_VIP3', 'P05': 'PK_FREE',
            }
            p.pkg_code = mapping.get(p_code, 'PK_FREE')
    
    if status_filter == 'history':
        # Lịch sử: Lấy tất cả
        pass
    elif status_filter:
        posts = posts.filter(status=int(status_filter))
        
    paginator = Paginator(posts, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'posts': page_obj,
        'status_filter': status_filter,
        'title': 'Quản lý Tin đăng'
    }
    return render(request, 'admin/post_list.html', context)


def admin_packet_list(request):
    """Danh sách gói dịch vụ giao diện mới"""
    packets = Packet.objects.all().order_by('price')
    paginator = Paginator(packets, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'packets': page_obj,
        'title': 'Quản lý Gói tin'
    }
    return render(request, 'admin/packet_list.html', context)


def admin_room_list(request):
    """Danh sách phòng giao diện mới"""
    rooms = Room.objects.select_related('categoryid').all().order_by('-roomid')
    paginator = Paginator(rooms, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {'rooms': page_obj, 'title': 'Quản lý Phòng'}
    return render(request, 'admin/room_list.html', context)


def admin_category_list(request):
    """Danh sách danh mục giao diện mới"""
    categories = Category.objects.all().order_by('categoryid')
    paginator = Paginator(categories, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {'categories': page_obj, 'title': 'Quản lý Danh mục'}
    return render(request, 'admin/category_list.html', context)


def admin_user_packet_list(request):
    """Danh sách gói của người dùng"""
    user_packets = UserPacket.objects.select_related('userid', 'packageid').all().order_by('-startdate')
    paginator = Paginator(user_packets, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {'user_packets': page_obj, 'title': 'Gói của người dùng'}
    return render(request, 'admin/user_packet_list.html', context)


def admin_payment_list(request):
    """Danh sách thanh toán (Quản lý)"""
    payments = Payments.objects.select_related('userid', 'userpacketid', 'paymenttypeid').all().order_by('-paymentdate')
    paginator = Paginator(payments, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {'payments': page_obj, 'title': 'Quản lý Thanh toán'}
    return render(request, 'admin/payment_list.html', context)


def admin_payment_type_list(request):
    """Danh sách phương thức thanh toán"""
    types = PaymentType.objects.all()
    paginator = Paginator(types, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {'items': page_obj, 'title': 'Phương thức thanh toán', 'model_name': 'payment-types'}
    return render(request, 'admin/generic_list.html', context)


def admin_priority_list(request):
    """Danh sách độ ưu tiên"""
    priorities = PostPriority.objects.all().order_by('displayorder')
    paginator = Paginator(priorities, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {'items': page_obj, 'title': 'Độ ưu tiên hiển thị', 'model_name': 'priorities'}
    return render(request, 'admin/generic_list.html', context)


# ====================== CƠ CHẾ CRUD CHUNG (MODERN UI) ======================

def get_model_from_name(model_name):
    """Helper để lấy Model class từ string name"""
    model_map = {
        'users': Users,
        'posts': RoomPost,
        'rooms': Room,
        'categories': Category,
        'packets': Packet,
        'user-packets': UserPacket,
        'payments': Payments,
        'payment-types': PaymentType,
        'priorities': PostPriority,
        'blogs': Blog,
    }
    return model_map.get(model_name)


def generate_unique_id(model_class, prefix, field_name='pk'):
    """Tự động sinh mã ID duy nhất cho Model"""
    import random
    import string
    
    while True:
        # Tạo chuỗi ngẫu nhiên 5 ký tự (chữ hoa và số)
        random_str = ''.join(random.choices(string.ascii_uppercase + string.digits, k=5))
        new_id = f"{prefix}{random_str}"
        
        # Kiểm tra xem ID đã tồn tại chưa
        filter_kwargs = {field_name: new_id}
        if not model_class.objects.filter(**filter_kwargs).exists():
            return new_id


def admin_generic_edit(request, model_name, pk=None):
    """Hàm xử lý Thêm/Sửa chung cho mọi Model với tính năng tự sinh ID"""
    model_class = get_model_from_name(model_name)
    if not model_class:
        messages.error(request, "Không tìm thấy dữ liệu yêu cầu!")
        return redirect('admin_dashboard')

    # Mapping tiền tố cho từng loại Model
    prefix_map = {
        'users': 'USR',
        'posts': 'POST',
        'rooms': 'RM',
        'categories': 'CAT',
        'packets': 'PKT',
        'user-packets': 'UPKT',
        'payments': 'PAY',
        'payment-types': 'PT',
        'priorities': 'PRI',
        'blogs': 'BLOG',
    }

    instance = None
    if pk:
        instance = get_object_or_404(model_class, pk=str(pk).strip())

    # Lấy danh sách ảnh nếu là Tin đăng hoặc Phòng
    room_images = []
    if instance:
        if model_name == 'posts':
            room_images = Images.objects.filter(roomid=instance.roomid)
        elif model_name == 'rooms':
            room_images = Images.objects.filter(roomid=instance)

    # Xác định field primary key
    pk_field_name = model_class._meta.pk.name

    # Mặc định luôn loại bỏ PK khỏi form (Add: tự sinh, Edit: không cho sửa)
    AdminForm = modelform_factory(model_class, exclude=[pk_field_name])

    # --- TÙY CHỈNH DROPDOWN GÓI DỊCH VỤ & KHÓA ID ---
    form = None
    readonly_info = []

    # Luôn hiển thị ID dưới dạng khóa khi chỉnh sửa
    if pk and instance:
        readonly_info.append({'label': 'Mã hệ thống (ID)', 'value': str(getattr(instance, pk_field_name))})

    if model_name == 'posts':
        from django import forms
        # Định nghĩa widget để trình duyệt nhận diện đúng kiểu datetime-local
        widgets = {
            'timestart': forms.DateTimeInput(attrs={'type': 'datetime-local', 'class': 'form-control'}, format='%Y-%m-%dT%H:%M'),
            'timestop': forms.DateTimeInput(attrs={'type': 'datetime-local', 'class': 'form-control'}, format='%Y-%m-%dT%H:%M'),
        }
        
        if pk:
            # Nếu là CHỈNH SỬA TIN ĐĂNG: Khóa thêm các trường quan trọng
            AdminForm = modelform_factory(model_class, exclude=[pk_field_name, 'userid', 'userpacketid', 'roomid', 'priorityid'], widgets=widgets)
            form = AdminForm(request.POST or None, request.FILES or None, instance=instance)
            
            # Bổ sung thông tin khóa cho Tin đăng
            if instance:
                readonly_info.extend([
                    {'label': 'Người đăng', 'value': str(instance.userid)},
                    {'label': 'Gói dịch vụ đã dùng', 'value': str(instance.userpacketid) if instance.userpacketid else 'Đăng lẻ (Không dùng gói)'},
                    {'label': 'Thông tin phòng', 'value': str(instance.roomid)},
                    {'label': 'Mức ưu tiên (VIP)', 'value': str(instance.priorityid)}
                ])
        else:
            # THÊM MỚI TIN ĐĂNG: Config sẵn thời gian, trạng thái, viewcount
            AdminForm = modelform_factory(model_class, exclude=[pk_field_name], widgets=widgets)
            
            now = timezone.localtime(timezone.now())
            future = now + timedelta(days=30)
            
            # Tạo instance và gán giá trị (Dùng format của datetime-local)
            temp_instance = model_class()
            temp_instance.status = 1
            temp_instance.viewcount = 0
            
            form = AdminForm(request.POST or None, request.FILES or None, instance=temp_instance)
            # Gán giá trị initial cho field datetime để khớp với format của widget
            form.fields['timestart'].initial = now.strftime('%Y-%m-%dT%H:%M')
            form.fields['timestop'].initial = future.strftime('%Y-%m-%dT%H:%M')
            
            print(f"DEBUG: Initial Time: {form.fields['timestart'].initial}")
            
            # Lọc đúng theo User cho dropdown Gói dịch vụ
            if request.method == 'POST' and request.POST.get('userid'):
                form.fields['userpacketid'].queryset = UserPacket.objects.filter(userid_id=request.POST.get('userid'))
            else:
                form.fields['userpacketid'].queryset = UserPacket.objects.none()
    else:
        form = AdminForm(request.POST or None, request.FILES or None, instance=instance)

    if request.method == 'POST':
        if form.is_valid():
            new_instance = form.save(commit=False)
            
            # Nếu là thêm mới, tự sinh ID
            if not pk:
                prefix = prefix_map.get(model_name, 'SH')
                generated_id = generate_unique_id(model_class, prefix, pk_field_name)
                setattr(new_instance, pk_field_name, generated_id)
            
            # Xử lý upload ảnh nếu là Tin đăng hoặc Phòng (Giới hạn tối đa 6 ảnh)
            if model_name in ['posts', 'rooms']:
                target_room = new_instance.roomid if model_name == 'posts' else new_instance
                current_image_count = Images.objects.filter(roomid=target_room).count()
                new_files = request.FILES.getlist('new_images')
                
                if current_image_count + len(new_files) > 6:
                    messages.error(request, f"Lỗi: Một phòng chỉ được có tối đa 6 hình ảnh. (Hiện có: {current_image_count})")
                    return redirect(request.path)

                for f in new_files:
                    img_id = generate_unique_id(Images, 'IMG', 'imageid')
                    from django.core.files.storage import FileSystemStorage
                    fs = FileSystemStorage()
                    filename = fs.save(f'rooms/{f.name}', f)
                    file_url = fs.url(filename)
                    
                    Images.objects.create(
                        imageid=img_id,
                        imageurl=file_url,
                        roomid=target_room
                    )

            # --- XỬ LÝ AVATAR NGƯỜI DÙNG (ADMIN) ---
            if model_name == 'users':
                avatar_file = request.FILES.get('avatar_file')
                if avatar_file:
                    from django.core.files.storage import FileSystemStorage
                    fs = FileSystemStorage()
                    filename = fs.save(f'avatars/{avatar_file.name}', avatar_file)
                    new_instance.avatar = fs.url(filename)

            # Logic Đăng tin (Gói vs Lẻ)
            if model_name == 'posts' and not pk:
                if request.POST.get('use_packet') == 'on':
                    new_instance.status = 1 # Đang hiển thị
                    messages.success(request, "Đã đăng tin sử dụng gói thành công!")
                else:
                    new_instance.status = 3 # Cần thanh toán
                    messages.info(request, "Tin đăng đã được lưu vào mục 'Cần thanh toán'.")
            elif model_name == 'posts' and pk:
                 messages.success(request, "Đã cập nhật thông tin thành công!")
            else:
                messages.success(request, f"Đã lưu thành công!")
            
            new_instance.save()

            # Mapping URL names để redirect chính xác (Xử lý các trường hợp số ít/số nhiều)
            url_map = {
                'categories': 'admin_category_list',
                'user-packets': 'admin_user_packet_list',
                'payment-types': 'admin_payment_type_list',
                'priorities': 'admin_priority_list',
            }
            redirect_url = url_map.get(model_name, f'admin_{model_name.rstrip("s")}_list')
            # Kiểm tra fallback nếu rstrip không đúng
            if model_name == 'users': redirect_url = 'admin_user_list'
            if model_name == 'posts': redirect_url = 'admin_post_list'
            if model_name == 'rooms': redirect_url = 'admin_room_list'
            if model_name == 'packets': redirect_url = 'admin_packet_list'
            if model_name == 'payments': redirect_url = 'admin_payment_list'

            return redirect(redirect_url)
    else:
        form = AdminForm(instance=instance)

    model_vn_names = {
        'users': 'Người dùng',
        'posts': 'Tin đăng',
        'rooms': 'Phòng',
        'categories': 'Danh mục',
        'packets': 'Gói dịch vụ',
        'user-packets': 'Gói của người dùng',
        'payments': 'Giao dịch thanh toán',
        'payment-types': 'Phương thức thanh toán',
        'priorities': 'Độ ưu tiên',
    }
    model_display_name = model_vn_names.get(model_name, model_name)

    context = {
        'form': form,
        'model_name': model_name,
        'model_display_name': model_display_name,
        'instance': instance,
        'is_add': pk is None,
        'room_images': room_images,
        'readonly_info': readonly_info,
        'title': ('Chỉnh sửa ' if pk else 'Thêm mới ') + model_display_name,
    }
    return render(request, 'admin/generic_form.html', context)


def admin_generic_delete(request, model_name, pk):
    """Hàm xử lý Xóa chung cho mọi Model"""
    model_class = get_model_from_name(model_name)
    if not model_class:
        return JsonResponse({'status': 'error', 'message': 'Invalid model'}, status=400)

    instance = get_object_or_404(model_class, pk=str(pk).strip())
    try:
        instance.delete()
        messages.success(request, f"Đã xóa thành công!")
    except Exception as e:
        # Xử lý lỗi ràng buộc dữ liệu (Foreign Key Constraint)
        error_msg = str(e)
        if 'conflicted with the REFERENCE constraint' in error_msg or '23000' in error_msg:
            friendly_msg = "Không thể xóa mục này vì nó đang được sử dụng ở các bảng khác (ví dụ: đang có lịch sử thanh toán hoặc tin đăng liên quan). Bạn nên ẩn mục này thay vì xóa!"
            messages.error(request, friendly_msg)
        else:
            messages.error(request, f"Lỗi hệ thống: {error_msg}")
    
    # Mapping URL names để redirect chính xác
    url_map = {
        'categories': 'admin_category_list',
        'user-packets': 'admin_user_packet_list',
        'payment-types': 'admin_payment_type_list',
        'priorities': 'admin_priority_list',
        'users': 'admin_user_list',
        'posts': 'admin_post_list',
        'rooms': 'admin_room_list',
        'packets': 'admin_packet_list',
        'payments': 'admin_payment_list',
    }
    redirect_url = url_map.get(model_name, f'admin_{model_name.rstrip("s")}_list')
    
    return redirect(redirect_url)


def admin_post_toggle_status(request, pk):
    """Ẩn/Hiện nhanh tin đăng"""
    post = get_object_or_404(RoomPost, pk=str(pk).strip())
    
    if post.status == 1:
        post.status = 0
        messages.success(request, f"Đã ẩn tin đăng '{post.title}' thành công!")
    else:
        post.status = 1
        messages.success(request, f"Đã hiển thị tin đăng '{post.title}' thành công!")
        
    post.save()
    return redirect('admin_post_list')


def admin_delete_image(request, pk):
    """Xóa một ảnh cụ thể"""
    image = get_object_or_404(Images, pk=str(pk).strip())
    image.delete()
    messages.success(request, "Đã xóa ảnh thành công!")
    return redirect(request.META.get('HTTP_REFERER', 'admin_post_list'))


# ====================== XÓA TIN ĐĂNG ======================
@login_required_custom
def delete_room_post(request, post_id):
    user_id = request.session.get('user_id')
    post = get_object_or_404(RoomPost, roompostid=post_id, userid__userid=user_id)

    try:
        with transaction.atomic():
            room = post.roomid
            # 1. Xóa ảnh trước
            Images.objects.filter(roomid=room).delete()
            # 2. Xóa tin đăng
            post.delete()
            # 3. Xóa thông tin phòng
            room.delete()
            
        messages.success(request, f"Đã xóa tin đăng thành công!")
    except Exception as e:
        messages.error(request, f"Lỗi khi xóa tin: {str(e)}")

    return redirect('management_posts')


# ====================== CHỈNH SỬA TIN ĐĂNG ======================
@login_required_custom
def edit_room_post(request, post_id):
    user_id = request.session.get('user_id')
    post = get_object_or_404(RoomPost, roompostid=post_id, userid__userid=user_id)
    room = post.roomid
    
    categories = Category.objects.all()
    
    # Lấy các gói tin đang hoạt động của User (Nếu muốn đổi gói)
    active_packets = UserPacket.objects.filter(
        userid__userid=user_id.strip(),
        status=1,
        remainingpost__gt=0,
        enddate__gte=timezone.now()
    ).select_related('packageid')

    if request.method == 'POST':
        try:
            with transaction.atomic():
                # 1. Cập nhật thông tin Phòng
                room.city = request.POST.get('city_name') or room.city
                room.district = request.POST.get('district_name') or room.district
                room.ward = request.POST.get('ward_name') or room.ward
                room.street = request.POST.get('address') or room.street
                area_val = request.POST.get('area')
                if area_val:
                    room.area = float(area_val)
                cat_id = request.POST.get('categoryid')
                if cat_id:
                    room.categoryid = Category.objects.get(categoryid=cat_id.strip())
                room.save()

                # 2. Cập nhật Tin đăng
                post.title = request.POST.get('title') or post.title
                post.description = request.POST.get('description') or post.description
                post.price = request.POST.get('price') or post.price
                post.save()

                # 3. Ảnh (Nếu có chọn lại)
                images = request.FILES.getlist('images')
                if images:
                    from django.core.files.storage import default_storage
                    import uuid
                    Images.objects.filter(roomid=room).delete()
                    for img in images:
                        # Lưu ảnh vào thư mục media/rooms/ (Giống post_room)
                        file_name = default_storage.save(f'rooms/{room.roomid}_{img.name}', img)
                        file_url = default_storage.url(file_name)
                        
                        img_id = f"I{uuid.uuid4().hex[:9].upper()}"
                        Images.objects.create(
                            imageid=img_id,
                            roomid=room,
                            imageurl=file_url
                        )
            
            messages.success(request, "Cập nhật tin đăng thành công!")
            return redirect('management_posts')
        except Exception as e:
            messages.error(request, f"Lỗi khi cập nhật: {str(e)}")

    context = {
        'post': post,
        'room': room,
        'categories': categories,
        'active_packets': active_packets,
        'is_edit': True # Cờ đánh dấu là trang sửa
    }
    return render(request, 'post_room.html', context)



# ====================== STAYHUB AI ASSISTANT ======================
from django.http import JsonResponse
from .ai_service import AIService
from django.views.decorators.csrf import csrf_exempt

@csrf_exempt
def ai_chat(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            user_message = data.get('message', '')
            
            if not user_message:
                return JsonResponse({'error': 'Message is empty'}, status=400)
            
            # Gọi service xử lý AI
            ai_response = AIService.get_ai_response(user_message)
            
            return JsonResponse(ai_response)
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=500)
    
    return JsonResponse({'error': 'Invalid request method'}, status=405)


# ====================== REPORT & CONTACT ======================

@login_required_custom
def report_post(request, post_id):
    if request.method == 'POST':
        user_id = request.session.get('user_id')
        user_obj = get_object_or_404(Users, userid=user_id.strip())
        post_obj = get_object_or_404(RoomPost, roompostid=post_id.strip())
        reason = request.POST.get('reason', '').strip()

        if not reason:
            messages.error(request, "Vui lòng nhập lý do báo cáo!")
            return redirect('room_detail', roompostid=post_id.strip())

        try:
            import uuid
            report_id = f"R{uuid.uuid4().hex[:9].upper()}"
            Report.objects.create(
                reportid=report_id,
                reason=reason,
                roompostid=post_obj,
                userid=user_obj,
                createat=timezone.now(),
                status=0
            )
            messages.success(request, "Cảm ơn bạn đã báo cáo. Chúng tôi sẽ xem xét tin đăng này!")
        except Exception as e:
            messages.error(request, f"Lỗi: {str(e)}")

        return redirect('room_detail', roompostid=post_id.strip())


def contact_view(request):
    if request.method == 'POST':
        fullname = request.POST.get('fullname', '').strip()
        email = request.POST.get('email', '').strip()
        subject = request.POST.get('subject', '').strip()
        message = request.POST.get('message', '').strip()

        if not all([fullname, email, subject, message]):
            messages.error(request, "Vui lòng điền đầy đủ thông tin!")
        else:
            try:
                import uuid
                contact_id = f"C{uuid.uuid4().hex[:9].upper()}"
                Contact.objects.create(
                    contactid=contact_id,
                    fullname=fullname,
                    email=email,
                    subject=subject,
                    message=message,
                    createat=timezone.now(),
                    status=0
                )
                messages.success(request, "Tin nhắn của bạn đã được gửi. Chúng tôi sẽ phản hồi sớm nhất!")
                return redirect('contact')
            except Exception as e:
                messages.error(request, f"Lỗi: {str(e)}")

    return render(request, 'contact.html')


# ====================== ADMIN: REPORTS & CONTACTS ======================

@admin_required_custom
def admin_report_list(request):
    reports = Report.objects.all().order_by('-createat')
    context = {
        'reports': reports,
        'title': 'Quản lý Báo cáo'
    }
    return render(request, 'admin/report_list.html', context)

@admin_required_custom
def admin_report_handle(request, report_id, action):
    report = get_object_or_404(Report, reportid=report_id)
    post = report.roompostid
    
    if action == 'hide':
        post.status = 0 # Khóa/Ẩn tin
        post.save()
        report.status = 1 # Đã xử lý
        messages.success(request, f"Đã khóa tin đăng: {post.title}")
    elif action == 'ignore':
        report.status = 2 # Bỏ qua
        messages.success(request, "Đã bỏ qua báo cáo này.")
    
    report.save()
    return redirect('admin_report_list')

@admin_required_custom
def admin_contact_list(request):
    contacts = Contact.objects.all().order_by('-createat')
    context = {
        'contacts': contacts,
        'title': 'Quản lý Liên hệ'
    }
    return render(request, 'admin/contact_list.html', context)

@admin_required_custom
def admin_contact_handle(request, contact_id):
    contact = get_object_or_404(Contact, contactid=contact_id)
    contact.status = 1 # Đã phản hồi
    contact.save()
    messages.success(request, f"Đã đánh dấu đã phản hồi cho: {contact.fullname}")
    return redirect('admin_contact_list')

# --- BLOG & KIẾN THỨC ---

def blog_list(request):
    """Danh sách các bài viết kiến thức real estate"""
    blogs = Blog.objects.filter(status=1).order_by('-createat')
    
    # Phân trang 6 bài mỗi trang
    paginator = Paginator(blogs, 6)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    return render(request, 'blog/blog_list.html', {'blogs': page_obj})

def blog_detail(request, blog_id):
    """Chi tiết một bài viết blog"""
    blog = get_object_or_404(Blog, blogid=blog_id.strip())
    # Lấy thêm các bài viết liên quan (cùng tác giả hoặc mới nhất)
    related_blogs = Blog.objects.filter(status=1).exclude(blogid=blog_id)[:3]
    
    return render(request, 'blog/blog_detail.html', {
        'blog': blog,
        'related_blogs': related_blogs
    })

def admin_blog_list(request):
    """Danh sách bài viết Blog (Giao diện Admin Custom)"""
    blogs = Blog.objects.all().order_by('-createat')
    paginator = Paginator(blogs, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {'items': page_obj, 'title': 'Quản lý Blog / Kiến thức', 'model_name': 'blogs'}
    return render(request, 'admin/generic_list.html', context)


