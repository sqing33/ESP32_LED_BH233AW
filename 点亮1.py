import serial
import time
import random
import sys

# ================= 配置 =================
SERIAL_PORT = 'COM3'  # 修改你的端口
BAUD_RATE = 115200
# =======================================

try:
    ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=0.1)
    time.sleep(2) # 等待ESP32重启
    print("连接成功！开始演示...")
except Exception as e:
    print(f"串口错误: {e}")
    sys.exit()

def send(cmd, val):
    msg = f"{cmd}:{val}\n"
    ser.write(msg.encode())

def animation_boot():
    print(">>> 开机自检")
    send("FRAME", 1)
    send("C", 1)
    send("S", 1)
    send("B", 4)
    send("T", 88)
    
    # 圆点跑马灯
    for _ in range(3):
        for i in range(6):
            send("D", 1 << i) # 每次亮一个点
            time.sleep(0.05)
    send("D", 0)
    time.sleep(0.5)

def mode_overheat():
    print(">>> 模拟升温 (负载测试)")
    send("S", 0) # 雪花灭
    send("FRAME", 1)
    send("C", 1)
    send("B", 3)
    
    # 模拟圆点慢转
    dot_state = 0
    for temp in range(25, 40):
        send("T", temp)
        # 圆点慢慢转
        send("D", 1 << (dot_state % 6))
        dot_state += 1
        
        if temp > 35:
            # 高温警报：雪花急促闪烁
            send("S", dot_state % 2) 
        
        time.sleep(0.2)
    
    time.sleep(1)

def mode_cooling():
    print(">>> 开启强力制冷模式")
    send("S", 1) # 雪花常亮
    send("B", 2) # 耗电中
    
    current_temp = 39
    dot_pos = 0
    
    while current_temp > -5:
        send("T", abs(current_temp))
        
        # 极速旋转风扇 (圆点)
        # 为了视觉效果，每次点亮3个点
        # 0b000111 -> 0b001110 -> ...
        mask = (7 << dot_pos) | (7 >> (6 - dot_pos))
        send("D", mask & 0x3F)
        
        dot_pos = (dot_pos + 1) % 6
        
        # 降温逻辑
        if dot_pos % 2 == 0: # 每转2下降低1度
            current_temp -= 1
        
        time.sleep(0.05) # 极快速度

    # 结冰闪烁
    for _ in range(5):
        send("T", 0)
        send("S", 0)
        time.sleep(0.2)
        send("S", 1)
        time.sleep(0.2)

def mode_charging():
    print(">>> 进入待机充电")
    send("T", 100) # 关闭数字 (固件里100会不显示? 固件里10是空白)
    # 固件T逻辑: val<10 tens=10. 如果val=100? 
    # 让我们修改逻辑：发送 T:999 让它熄灭或者发送 T:1010
    # 暂时发个 T:25 代表室温
    send("T", 25)
    send("S", 0)
    send("D", 0)
    send("C", 1)
    send("FRAME", 1)
    
    for _ in range(3): # 充3轮
        for bat in range(5): # 0 -> 4
            send("B", bat)
            time.sleep(0.5)

# ================= 主程序 =================
if __name__ == "__main__":
    # 清空屏幕
    send("T", 0)
    send("D", 0)
    send("B", 0)
    send("FRAME", 0)
    send("S", 0)
    send("C", 0)
    time.sleep(1)

    while True:
        animation_boot()
        mode_overheat()
        mode_cooling()
        mode_charging()
        print("--- 循环 ---")
