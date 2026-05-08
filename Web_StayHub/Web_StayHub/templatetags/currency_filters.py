from django import template

register = template.Library()

@register.filter(name='currency')
def currency(value):
    try:
        # Chuyển đổi sang float trước để xử lý các trường hợp số thực
        val = float(value)
        # Định dạng với dấu chấm phân cách hàng nghìn kiểu VN
        return "{:,.0f}".format(val).replace(",", ".")
    except (ValueError, TypeError):
        return value
