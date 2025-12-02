import requests
import time
import csv
import os
import datetime

# --- CẤU HÌNH ---
BLYNK_AUTH_TOKEN = "-O_6FJOqwq6qT1ld0A4hvo1XCQox3L7n" # Token của bạn
BLYNK_SERVER = "https://blynk.cloud" 
# BLYNK_SERVER = "https://sgp1.blynk.cloud" 

# Tên file CSV để lưu dữ liệu
CSV_FILENAME = "history.csv"

def save_to_csv(data_list):
    """Hàm phụ trợ: Ghi dữ liệu vào file CSV"""
    try:
        # Kiểm tra file có tồn tại không để ghi tiêu đề
        file_exists = os.path.isfile(CSV_FILENAME)
        
        # Lấy thời gian hiện tại
        current_time = datetime.datetime.now().strftime("%m/%d/%Y %H:%M")
        
        # Mở file ở chế độ 'append' (ghi nối tiếp)
        with open(CSV_FILENAME, mode='a', newline='', encoding='utf-8') as file:
            writer = csv.writer(file)
            
            # Nếu file chưa tồn tại, ghi dòng tiêu đề trước
            if not file_exists:
                # Giả định thứ tự V0, V1, V2, V3 tương ứng với các cảm biến của bạn
                # Bạn có thể đổi tên cột cho đúng với thực tế
                header = ["Time", "Temperature (V0)", "Air_Humidity (V1)", "Soil_Moisture (V2)", "Light (V3)"]
                writer.writerow(header)
            
            # Ghi dòng dữ liệu: [Thời gian, V0, V1, V2, V3]
            writer.writerow([current_time] + data_list)
            print(f"💾 Đã lưu dữ liệu vào '{CSV_FILENAME}'")
            
    except Exception as e:
        print(f"⚠️ Lỗi khi lưu file CSV: {e}")

def get_data_from_blynk():
    """Hàm lấy dữ liệu từ Server Blynk và lưu vào CSV"""
    try:
        # Cấu trúc API chuẩn: /external/api/get?token={token}&{pin}
        data = [0, 0, 0, 0]
        # Lấy dữ liệu từ V0 đến V3
        for i in range(4):
            api_url = f"{BLYNK_SERVER}/external/api/get?token={BLYNK_AUTH_TOKEN}&V{i}"
            response = requests.get(api_url, timeout=5)
            
            if response.status_code == 200:
                # Chuyển đổi sang float để tính toán sau này
                val = float(response.text)
                data[i] = val
            else:
                print(f"❌ Lỗi Server V{i}: {response.status_code}")
                return None
        
        if data:
            save_to_csv(data)
            
        return data

    except Exception as e:
        print(f"⚠️ Lỗi kết nối mạng: {e}")
        return None

def send_data_to_blynk(pin, value):
    """Hàm gửi dữ liệu lên Server Blynk"""
    try:
        api_url = f"{BLYNK_SERVER}/external/api/update?token={BLYNK_AUTH_TOKEN}&{pin}={value}"
        response = requests.get(api_url, timeout=5)
        
        if response.status_code == 200:
            print(f"✅ Gửi dữ liệu thành công: {pin} = {value}")
        else:
            print(f"❌ Lỗi gửi dữ liệu: {response.status_code}")
            
    except Exception as e:
        print(f"⚠️ Lỗi kết nối mạng khi gửi dữ liệu: {e}")

# --- VÒNG LẶP CHÍNH ---
if __name__ == "__main__":
    while True:
        data = get_data_from_blynk()
        if data:
            temperature, air_humidity, soil_moisture, light = data
            save_to_csv(data)
            print(f"🌡️ Nhiệt độ: {temperature} °C | 💧 Độ ẩm không khí: {air_humidity} % | 🌱 Độ ẩm đất: {soil_moisture} % | ☀️ Ánh sáng: {light} lx")
        else:
            print("⚠️ Không lấy được dữ liệu từ Blynk.")
        
        # Chờ 10 phút trước khi lấy dữ liệu tiếp
        time.sleep(60)