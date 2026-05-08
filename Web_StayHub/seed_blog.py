import os
import django
import sys

# Set up Django environment
sys.path.append(os.getcwd())
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'Web_StayHub.settings')
django.setup()

from Web_StayHub.models import Blog, Users

def seed_blog():
    # Find an admin or any user to be the author
    user = Users.objects.filter(role__icontains='Admin').first() or Users.objects.first()
    
    if not user:
        print("No users found in database. Please create a user first.")
        return

    sample_blogs = [
        {
            'id': 'BLOG001',
            'title': '5 Kinh nghiệm xương máu khi đi thuê phòng trọ sinh viên',
            'summary': 'Thuê phòng trọ là bước ngoặt quan trọng của sinh viên. Đừng để bị lừa với những chiêu trò tinh vi. Hãy đọc ngay 5 lưu ý này.',
            'content': """
                <p>Đi thuê phòng trọ lần đầu, đặc biệt là với các bạn tân sinh viên, luôn tiềm ẩn nhiều rủi ro. Dưới đây là những kinh nghiệm giúp bạn tìm được nơi ở ưng ý:</p>
                <h2>1. Luôn kiểm tra kỹ hợp đồng thuê nhà</h2>
                <p>Hợp đồng là văn bản pháp lý quan trọng nhất. Hãy chắc chắn rằng các khoản phí như tiền điện, nước, internet, vệ sinh được ghi rõ ràng. Đặc biệt lưu ý về tiền đặt cọc và điều kiện hoàn cọc.</p>
                <blockquote>"Đừng bao giờ đặt cọc tiền nếu bạn chưa cầm trên tay hợp đồng có chữ ký của chủ nhà."</blockquote>
                <h2>2. Khảo sát khu vực xung quanh</h2>
                <p>Hãy dành thời gian đi quanh khu trọ vào các thời điểm khác nhau trong ngày. Buổi tối có quá ồn ào không? Có hay bị ngập lụt khi mưa không? An ninh khu vực ra sao?</p>
                <h2>3. Kiểm tra hệ thống điện nước</h2>
                <p>Hãy thử bật vòi nước, xả bồn cầu, bật đèn và các ổ cắm điện. Nếu thấy có dấu hiệu hỏng hóc, hãy yêu cầu chủ nhà sửa chữa trước khi dời đến.</p>
                <p>Hy vọng những chia sẻ này sẽ giúp bạn tìm được một căn phòng trọ an toàn và thoải mái để tập trung học tập!</p>
            """,
            'image': 'https://images.unsplash.com/photo-1522708323590-d24dbb6b0267?ixlib=rb-4.0.3&auto=format&fit=crop&w=1200&q=80'
        },
        {
            'id': 'BLOG002',
            'title': 'Cách trang trí phòng trọ 15m2 cực xinh với chi phí thấp',
            'summary': 'Bạn muốn biến căn phòng trọ đơn điệu thành một không gian sống "chill" như trên Pinterest? Chỉ với 2 triệu đồng, bạn hoàn toàn có thể làm được.',
            'content': """
                <p>Không gian nhỏ không có nghĩa là không thể đẹp. Với một chút sáng tạo, bạn có thể biến phòng trọ 15m2 của mình trở nên lung linh hơn bao giờ hết.</p>
                <h2>1. Sử dụng tông màu sáng</h2>
                <p>Màu trắng, kem hoặc pastel sẽ giúp căn phòng trông rộng rãi và thoáng đãng hơn. Bạn có thể sử dụng giấy dán tường để làm mới không gian mà không tốn quá nhiều công sức.</p>
                <h2>2. Tận dụng ánh sáng tự nhiên và đèn trang trí</h2>
                <p>Hãy để ánh sáng tràn vào phòng nhiều nhất có thể. Buổi tối, hãy sử dụng các dải đèn LED (fairy lights) để tạo không gian ấm cúng và thư giãn.</p>
                <h2>3. Nội thất đa năng</h2>
                <p>Sử dụng các loại kệ treo tường hoặc giường có ngăn kéo để tiết kiệm diện tích sàn. Càng ít đồ đạc dưới sàn, phòng càng trông rộng hơn.</p>
            """,
            'image': 'https://images.unsplash.com/photo-1513694203232-719a280e022f?ixlib=rb-4.0.3&auto=format&fit=crop&w=1200&q=80'
        }
    ]

    for data in sample_blogs:
        Blog.objects.update_or_create(
            blogid=data['id'],
            defaults={
                'title': data['title'],
                'summary': data['summary'],
                'content': data['content'],
                'image': data['image'],
                'userid': user.userid.strip(),
                'status': 1
            }
        )
    print("Seeded sample blog posts successfully!")

if __name__ == "__main__":
    seed_blog()
