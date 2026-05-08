import hashlib
import hmac
import urllib.parse


class VNPay:
    def __init__(self):
        self.request_data = {}

    def get_payment_url(self, vnpay_payment_url, secret_key):
        # 1. Sắp xếp tham số theo alphabet (Bắt buộc theo tài liệu)
        input_data = sorted(self.request_data.items())

        # 2. Tạo chuỗi băm (Hash Data) và chuỗi truy vấn (Query String)
        hashdata = ""
        query = ""
        i = 0

        for key, val in input_data:
            if val:
                # Tài liệu yêu cầu urlencode cả key và value cho chuỗi băm
                if i == 1:
                    hashdata += '&' + urllib.parse.quote_plus(key) + "=" + urllib.parse.quote_plus(str(val))
                else:
                    hashdata += urllib.parse.quote_plus(key) + "=" + urllib.parse.quote_plus(str(val))
                    i = 1
                # Tạo chuỗi truy vấn cho URL
                query += urllib.parse.quote_plus(key) + "=" + urllib.parse.quote_plus(str(val)) + '&'

        # 3. Tính toán SecureHash bằng HMAC-SHA512
        vnp_SecureHash = hmac.new(
            secret_key.encode('utf-8'),
            hashdata.encode('utf-8'),
            hashlib.sha512
        ).hexdigest()

        # 4. Trả về URL hoàn chỉnh
        return vnpay_payment_url + "?" + query + 'vnp_SecureHash=' + vnp_SecureHash