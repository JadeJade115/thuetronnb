import json
import google.generativeai as genai
from django.conf import settings
from .models import RoomPost, Category, Blog
from django.db.models import Q
from django.utils import timezone

# 1. Định nghĩa các Tool (Hàm) để Gemini có thể gọi
def search_rooms_db(location: str = None, min_price: float = None, max_price: float = None, category_name: str = None, min_area: float = None):
    """
    Tìm kiếm các phòng trọ/căn hộ trong cơ sở dữ liệu StayHub dựa trên vị trí, giá, diện tích và loại hình.
    Args:
        location: Khu vực, thành phố hoặc quận huyện (ví dụ: "Hà Nội", "Quận 1")
        min_price: Giá thấp nhất (VNĐ)
        max_price: Giá cao nhất (VNĐ)
        category_name: Tên danh mục (ví dụ: "Phòng trọ", "Căn hộ chung cư")
        min_area: Diện tích tối thiểu (m2)
    """
    try:
        queryset = RoomPost.objects.filter(status=1).select_related('roomid', 'roomid__categoryid')
        
        if location:
            queryset = queryset.filter(
                Q(roomid__city__icontains=location) | 
                Q(roomid__district__icontains=location) |
                Q(roomid__ward__icontains=location) |
                Q(roomid__street__icontains=location) |
                Q(title__icontains=location)
            )
        
        if min_price:
            queryset = queryset.filter(price__gte=min_price)
        
        if max_price:
            queryset = queryset.filter(price__lte=max_price)
            
        if category_name:
            queryset = queryset.filter(roomid__categoryid__name__icontains=category_name)

        if min_area:
            queryset = queryset.filter(roomid__area__gte=min_area)
            
        results = queryset.order_by('priorityid__displayorder', '-timestart')[:5]
        
        rooms = []
        for p in results:
            rooms.append({
                'id': p.roompostid.strip(),
                'title': p.title,
                'price': f"{float(p.price):,.0f} VNĐ/tháng",
                'location': f"{p.roomid.street}, {p.roomid.ward}, {p.roomid.district}, {p.roomid.city}",
                'area': f"{p.roomid.area} m2",
                'description': p.description[:200] + "...",
                'url': f"/room/{p.roompostid.strip()}/"
            })
        
        if not rooms:
            return "Không tìm thấy phòng nào phù hợp với yêu cầu của bạn. Hãy thử điều chỉnh bộ lọc nhé!"
            
        return rooms
    except Exception as e:
        return f"Lỗi truy vấn database: {str(e)}"

def search_blogs_db(query: str):
    """
    Tìm kiếm các bài viết hướng dẫn, kiến thức, kinh nghiệm thuê nhà trong Blog của StayHub.
    Args:
        query: Từ khóa tìm kiếm (ví dụ: "kinh nghiệm thuê phòng", "trang trí phòng trọ")
    """
    try:
        results = Blog.objects.filter(
            Q(status=1) & 
            (Q(title__icontains=query) | Q(summary__icontains=query) | Q(content__icontains=query))
        ).order_by('-createat')[:3]
        
        blogs = []
        for b in results:
            blogs.append({
                'title': b.title,
                'summary': b.summary,
                'url': f"/blog/{b.blogid}/"
            })
        
        if not blogs:
            return "Không tìm thấy bài viết nào liên quan đến yêu cầu của bạn."
            
        return blogs
    except Exception as e:
        return f"Lỗi truy vấn blog: {str(e)}"

def get_system_stats():
    """Lấy thông tin tổng quan về hệ thống (số lượng phòng, danh mục)."""
    try:
        total_rooms = RoomPost.objects.filter(status=1).count()
        categories = list(Category.objects.values_list('name', flat=True))
        return {
            'total_active_posts': total_rooms,
            'available_categories': categories,
            'system_name': 'StayHub - Hệ thống tìm phòng trọ thông minh'
        }
    except Exception as e:
        return f"Lỗi: {str(e)}"

class AIService:
    @staticmethod
    def get_ai_response(user_message):
        """
        Sử dụng Gemini API để trả lời và gợi ý phòng dựa trên dữ liệu thật.
        """
        # Tắt hoàn toàn Gemini theo yêu cầu của người dùng để tránh lỗi 404
        return AIService.get_mock_response(user_message)

    @staticmethod
    def get_mock_response(user_message):
        """Hàm tìm kiếm thủ công dựa trên từ khóa (Không cần AI)"""
        msg_lower = user_message.lower()
        
        # Mapping các biến thể từ khóa địa điểm
        location_map = {
            'hà nội': ['hà nội', 'ha noi', 'hn'],
            'hồ chí minh': ['hồ chí minh', 'hcm', 'sài gòn', 'sai gon', 'hồ chí mình'],
            'cầu giấy': ['cầu giấy', 'cau giay'],
            'đống đa': ['đống đa', 'dong da'],
            'thanh xuân': ['thanh xuân', 'thanh xuan'],
            'ba đình': ['ba đình', 'ba dinh'],
            'hai bà trưng': ['hai bà trưng', 'hai ba trung'],
            'nam từ liêm': ['nam từ liêm', 'nam tu liem'],
            'bắc từ liêm': ['bắc từ liêm', 'bac tu liem'],
            'tây hồ': ['tây hồ', 'tay ho'],
            'long biên': ['long biên', 'long bien'],
            'hoàng mai': ['hoàng mai', 'hoang mai'],
        }
        
        found_loc = None
        queryset = RoomPost.objects.filter(status=1).select_related('roomid')
        
        for official_name, variations in location_map.items():
            if any(v in msg_lower for v in variations):
                found_loc = official_name
                queryset = queryset.filter(
                    Q(roomid__city__icontains=official_name) | 
                    Q(roomid__district__icontains=official_name) |
                    Q(title__icontains=official_name)
                )
                break

        results = queryset.order_by('-timestart')[:3]
        recommendations = []
        for p in results:
            recommendations.append({
                'title': p.title,
                'price': f"{float(p.price)/1000000:.1f} triệu/tháng",
                'url': f"/room/{p.roompostid.strip()}/",
                'location': f"{p.roomid.district}, {p.roomid.city}"
            })
        
        if found_loc:
            if recommendations:
                message = f"Dạ, mình đã tìm thấy một số phòng tại khu vực **{found_loc.title()}** cho bạn rồi đây:"
            else:
                message = f"Rất tiếc, hiện tại hệ thống chưa có tin đăng nào ở khu vực **{found_loc.title()}**. Bạn thử tìm ở khu vực khác xem sao nhé!"
        else:
            message = "Chào bạn! Mình là StayHub Assistant. Hiện tại hệ thống AI đang bảo trì, mình xin gợi ý một số phòng mới nhất trên hệ thống nhé:"
            
        return {
            'message': message,
            'recommendations': recommendations
        }
