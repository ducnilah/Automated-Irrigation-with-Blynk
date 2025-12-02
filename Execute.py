import joblib
import numpy as np
import warnings
import requests
import os
import datetime
import time
import pandas as pd
import sys

# Import các module
from openai import OpenAI
from Data import get_data_from_blynk, send_data_to_blynk

# Xử lý phím bấm Non-blocking
try:
    import msvcrt
    IS_WINDOWS = True
except ImportError:
    IS_WINDOWS = False
    import select
    import tty
    import termios

warnings.filterwarnings("ignore")

# --- CẤU HÌNH ---
OWM_API_KEY = "807a92b34dc2c718ed7e2d4add298f84"
CITY_NAME = "Hanoi"
COUNTRY_CODE = "VN"
MODEL_PATH = "pump_model_balanced.pkl"
CSV_FILE = "history.csv" # File lịch sử mà Data.py ghi vào

# ==========================================================
# CÁC HÀM HỖ TRỢ GIAO DIỆN & HỆ THỐNG
# ==========================================================
def clear_screen():
    os.system('cls' if os.name == 'nt' else 'clear')

def check_stop_key():
    if IS_WINDOWS:
        if msvcrt.kbhit():
            key = msvcrt.getch()
            if key == b'0': return True
    else:
        if sys.stdin in select.select([sys.stdin], [], [], 0)[0]:
            if sys.stdin.read(1) == '0': return True
    return False

def print_dashboard(mode, sensor_data, weather_data, status, extra_info=""):
    clear_screen()
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print("╔════════════════════════════════════════════════════╗")
    print(f"║   HỆ THỐNG TƯỚI TIÊU THÔNG MINH - {now}  ║")
    print("╠════════════════════════════════════════════════════╣")
    print(f"║ CHẾ ĐỘ: {mode:<42} ║")
    print("╠════════════════════════════════════════════════════╣")
    
    if sensor_data:
        print(f"║ 📡 CẢM BIẾN (Real-time):                           ║")
        print(f"║    - Độ ẩm đất:      {sensor_data[2]:<5} %                       ║") 
        print(f"║    - Nhiệt độ:       {sensor_data[0]:<5} °C                      ║")
        print(f"║    - Độ ẩm KK:       {sensor_data[1]:<5} %                       ║")
    else:
        print("║ 📡 CẢM BIẾN: Đang mất kết nối...                   ║")

    if weather_data:
        print("╠════════════════════════════════════════════════════╣")
        print(f"║ ☁️  THỜI TIẾT (Dự báo 24h):                         ║")
        print(f"║    - Mưa dự kiến:    {weather_data['tong_mua_24h']:<5} mm                      ║")
    
    print("╠════════════════════════════════════════════════════╣")
    print(f"║ ⚙️  TRẠNG THÁI BƠM: {status:<29} ║")
    if extra_info: print(f"║ ℹ️  GHI CHÚ: {extra_info:<36} ║")
            
    print("╠════════════════════════════════════════════════════╣")
    print("║          NHẤN PHÍM '0' ĐỂ DỪNG CHƯƠNG TRÌNH        ║")
    print("╚════════════════════════════════════════════════════╝")

# ==========================================================
# CÁC HÀM LOGIC & PHÂN TÍCH
# ==========================================================
def lay_du_bao_thoi_tiet(city=CITY_NAME, api_key=OWM_API_KEY):
    try:
        url = f"http://api.openweathermap.org/data/2.5/forecast?q={city},{COUNTRY_CODE}&appid={api_key}&units=metric&lang=vi"
        resp = requests.get(url, timeout=5)
        if resp.status_code != 200: return None
        d = resp.json()
        rain_sum = 0
        for item in d['list'][:8]:
            if 'rain' in item and '3h' in item['rain']: rain_sum += item['rain']['3h']
        return {"tong_mua_24h": round(rain_sum, 2)}
    except: return None

def tai_model_va_du_bao(soil_moist, temp, air_humid, light, rain, 
                        model_path='pump_model_balanced.pkl'):
    """
    Hàm dự báo độc lập:
    - Không cần file 'soil_bins.pkl' -> Tự tính mức độ ẩm bằng công thức chia 20.
    - Không cần file 'knn_imputer.pkl' -> Tự xử lý dữ liệu lỗi/thiếu.
    """
    try:
        # 1. Tải model (Chỉ cần duy nhất file này)
        model = joblib.load(model_path)

        # 3. TÁI TẠO ĐẶC TRƯNG (FEATURE ENGINEERING) - THỦ CÔNG
        
        # A. Binning Soil Moisture (Chia mức độ ẩm)
        # Công thức: Lấy phần nguyên của (Độ ẩm / 20)
        # Ví dụ: 34% / 20 = 1.7 -> Mức 1.
        soil_level = int(soil_moist / 20)
        
        # Kẹp giá trị trong khoảng 0-4 (để tránh lỗi nếu độ ẩm > 100 hoặc < 0)
        if soil_level > 4: soil_level = 4
        if soil_level < 0: soil_level = 0

        # B. Tính chỉ số sức ép môi trường (Env_Stress_Index)
        # Công thức: (Nhiệt độ * (Ánh sáng + 1)) / (Độ ẩm KK + 1)
        stress_index = (temp * (light + 1)) / (air_humid + 1)
        
        # 4. Tạo DataFrame đầu vào
        # QUAN TRỌNG: Tên cột phải khớp 100% với lúc train model mới nhất
        input_data = pd.DataFrame({
            'Soil_Moisture_Level': [soil_level],  # Cột này giờ là số tự tính (0-4)
            'Temperature':         [temp],
            'Air_humidity':        [air_humid],
            'Light':               [light],
            'Rain':                [rain],
            'Env_Stress_Index':    [stress_index] # Cột tự tính
        })
        
        # 5. Dự đoán
        prediction = model.predict(input_data)[0]
        
        # Lấy độ tin cậy
        confidence = max(model.predict_proba(input_data)[0]) * 100
        
        return int(prediction), confidence

    except FileNotFoundError:
        return None, f"Lỗi: Không tìm thấy file model '{model_path}'"
    except Exception as e:
        return None, f"Lỗi hệ thống: {str(e)}"
    
def analyze_light_history(csv_file=CSV_FILE):
    """
    Phân tích độ sáng trung bình 7 ngày qua (Dùng vòng lặp for).
    """
    if not os.path.exists(csv_file):
        return "CHƯA CÓ FILE DATA", []

    try:
        df = pd.read_csv(csv_file)
        if df.shape[1] < 5: return "FILE CSV KHÔNG ĐỦ CỘT", []
        print(df['Time'])
        df['Time'] = pd.to_datetime(df.iloc[:, 0])
        seven_days_ago = datetime.datetime.now() - datetime.timedelta(days=7)
        df_7days = df[df['Time'] >= seven_days_ago]

        if df_7days.empty: return "CHƯA ĐỦ DỮ LIỆU", []

        # --- BẮT ĐẦU PHẦN SỬA LẠI BẰNG FOR ---
        
        # 1. Tạo dictionary để lưu tạm: { ngày: [tổng_sáng, số_lần_đo] }
        temp_data = {}

        # 2. Lặp qua từng dòng dữ liệu (Cột Time và Cột Light - index 4)
        # Sử dụng zip để lặp song song 2 cột này cho nhanh
        for time_val, light_val in zip(df_7days['Time'], df_7days.iloc[:, 4]):
            
            # Lấy ngày (bỏ giờ phút)
            current_date = time_val.date()
            
            # Đảm bảo light_val là số thực để tính toán
            try:
                val = float(light_val)
            except:
                continue # Bỏ qua nếu dữ liệu lỗi không phải số

            # Nếu ngày này chưa có trong dict thì tạo mới
            if current_date not in temp_data:
                temp_data[current_date] = {'sum': 0, 'count': 0}
            
            # Cộng dồn
            temp_data[current_date]['sum'] += val
            temp_data[current_date]['count'] += 1

        # 3. Tính trung bình từ dữ liệu đã gom
        daily_avg = {}
        for date_key, info in temp_data.items():
            if info['count'] > 0:
                daily_avg[date_key] = info['sum'] / info['count']
            else:
                daily_avg[date_key] = 0

        # --- KẾT THÚC PHẦN SỬA ---
        
        details = []
        is_bad = False
        
        # Duyệt qua kết quả để tạo báo cáo (daily_avg giờ là dict nên dùng .items() vẫn ok)
        for date, avg_light in daily_avg.items():
            status = "ĐỘ SÁNG ỔN ĐỊNH"
            if avg_light < 4000: 
                status = "THIẾU SÁNG"
            elif avg_light > 8000: 
                status = "THỪA SÁNG"
            details.append(f"- {date}: {avg_light:.0f} lx ({status})")

        return status, details

    except Exception as e:
        return f"LỖI: {str(e)}", []

# ==========================================================
# CÁC OPTION CHẠY
# ==========================================================
def run_option_1():
    try:
        target = float(input(">> Nhập độ ẩm đất mục tiêu (%): "))
        hour_on = int(input(">> Nhập giờ tưới (0-23): "))
    except: return

    print("Đang khởi động...")
    time.sleep(1)
    while True:
        if check_stop_key(): break
        now_h = datetime.datetime.now().hour
        data = get_data_from_blynk()
        stt, msg = "ĐANG TẮT", f"Chờ đến {hour_on}h"

        if now_h == hour_on:
            if data:
                if data[2] < target:
                    send_data_to_blynk("V4", 1)
                    stt, msg = "✅ ĐANG BẬT", f"Độ ẩm {data[2]}% < {target}%"
                else:
                    send_data_to_blynk("V4", 0)
                    stt, msg = "❌ ĐANG TẮT", "Đã đạt độ ẩm mục tiêu"
        else:
            send_data_to_blynk("V4", 0)

        print_dashboard("1. ĐỘ ẨM MỤC TIÊU", data, None, stt, msg)
        time.sleep(2)

def run_option_2():
    print("Đang khởi động AI...")
    time.sleep(1)
    last_run_hour = -1 
    while True:
        if check_stop_key(): 
            send_data_to_blynk("V4", 0)
            break
        current_hour = datetime.datetime.now().hour
        
        if current_hour != last_run_hour:
            while True:
                if check_stop_key():
                    send_data_to_blynk("V4", 0)
                    return 
                data = get_data_from_blynk()
                weather = lay_du_bao_thoi_tiet()
                stt, msg = "ĐANG XỬ LÝ...", "Đang kiểm tra điều kiện..."

                if data and weather:
                    decision = tai_model_va_du_bao(data[2], data[0], 0, data[3], weather['tong_mua_24h'])[0]
                    if decision == 1:
                        send_data_to_blynk("V4", 1)
                        stt, msg = "✅ AI: ĐANG TƯỚI", "Chờ 1 phút..."
                        print_dashboard("2. AI (ĐANG TƯỚI...)", data, weather, stt, msg)
                        for _ in range(600): 
                            if check_stop_key(): 
                                send_data_to_blynk("V4", 0)
                                return
                            time.sleep(0.1)
                    else:
                        send_data_to_blynk("V4", 0)
                        stt, msg = "❌ AI: ĐÃ TẮT", "Xong việc."
                        print_dashboard("2. AI (HOÀN THÀNH)", data, weather, stt, msg)
                        time.sleep(3)
                        last_run_hour = current_hour 
                        break 
                else:
                    print_dashboard("2. AI (MẤT KẾT NỐI)", None, None, "LỖI MẠNG", "Thử lại sau 10s")
                    time.sleep(10)
        else:
            data = get_data_from_blynk()
            send_data_to_blynk("V4", 0)
            next_hour = (current_hour + 1) % 24
            stt, msg = "💤 ĐANG CHỜ...", f"Chờ {next_hour}:00"
            print_dashboard("2. AI (CHẾ ĐỘ CHỜ)", data, None, stt, msg)
            for _ in range(20): 
                if check_stop_key(): 
                    send_data_to_blynk("V4", 0)
                    return
                time.sleep(0.1)

def show_light_report():
    """Hiển thị báo cáo chi tiết"""
    clear_screen()
    print("🔍 ĐANG PHÂN TÍCH DỮ LIỆU LỊCH SỬ...")
    status, details = analyze_light_history()
    
    print("\n╔════════════════════════════════════════╗")
    print(f"║ BÁO CÁO ÁNH SÁNG (7 NGÀY GẦN NHẤT)     ║")
    print("╠════════════════════════════════════════╣")
    print(f"║ TRẠNG THÁI: {status:<26} ║")
    print("╠════════════════════════════════════════╣")
    print("║ CHI TIẾT TỪNG NGÀY:                    ║")
    if not details:
        print("║ (Không có dữ liệu)                     ║")
    else:
        for line in details:
            print(f"║ {line:<38} ║")
    print("╚════════════════════════════════════════╝")
    print("\nNhấn Enter để quay lại Menu...")
    input()

# ==========================================================
# MAIN
# ==========================================================
if __name__ == "__main__":
    while True:
        # Lấy trạng thái ánh sáng tóm tắt để hiện lên Menu
        light_status_summary, _ = analyze_light_history()
        
        clear_screen()
        print("╔════════════════════════════════════════╗")
        print("║      MENU ĐIỀU KHIỂN HỆ THỐNG          ║")
        print("╠════════════════════════════════════════╣")
        print(f"║ ☀️  LIGHT STATUS: {light_status_summary:<20}  ║") # Dòng mới thêm
        print("╠════════════════════════════════════════╣")
        print("║ 1. Bật bơm theo ĐỘ ẨM MỤC TIÊU         ║")
        print("║ 2. Bật bơm theo AI (Random Forest)     ║")
        print("║ 0. Thoát chương trình                  ║")
        print("╚════════════════════════════════════════╝")
        
        choice = input(">> Chọn chế độ: ")

        if choice == "1": run_option_1()
        elif choice == "2": run_option_2()
        elif choice == "0": 
            send_data_to_blynk("V4", 0) 
            print("Tạm biệt!")
            break
        else:
            print("Sai cú pháp!")
            time.sleep(1)