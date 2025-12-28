import serial
import time
import random
import math

# ================= 配置区域 =================
SERIAL_PORT = 'COM3'  # 请替换为你的实际端口
BAUD_RATE = 115200
# ===========================================

try:
    ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=0.1)
    time.sleep(2)
    print(">>> 仪表盘系统启动...")
except Exception as e:
    print(f"无法连接串口: {e}")
    exit()

def send(cmd, val):
    """发送指令给 ESP32"""
    msg = f"{cmd}:{val}\n"
    ser.write(msg.encode())

# ================= 特效函数 =================

def gauge_sweep():
    """开机自检：指针扫表特效"""
    print("--- 自检启动 (Gauge Sweep) ---")
    send("T", 0)       # 速度归零
    send("FRAME", 1)   # 开启外框
    send("B", 0)       # 氮气排空
    send("S", 0)       # 涡轮关
    send("C", 0)       # 警告关
    
    # 转速表打满
    for i in range(7): # 0到6
        mask = (1 << i) - 1 # 生成 1, 11, 111...
        send("D", mask)
        send("T", i * 11) # 速度伴随跳动
        time.sleep(0.08)
    
    send("S", 1) # 涡轮灯闪一下
    time.sleep(0.2)
    send("S", 0)
    
    # 转速表回落
    for i in range(6, -1, -1):
        mask = (1 << i) - 1
        send("D", mask)
        send("T", i * 11)
        time.sleep(0.08)
    
    time.sleep(0.5)

def idle_mode():
    """怠速模式：模拟引擎轻微震动"""
    print("--- 引擎怠速 (Idling) ---")
    send("T", 0)
    send("FRAME", 1)
    send("B", 4) # 氮气满
    
    for _ in range(10): # 呼吸几次
        # 模拟转速在 1格 和 2格 之间跳动
        send("D", 1) 
        time.sleep(random.uniform(0.1, 0.3))
        send("D", 3) # 0b11 (两格)
        time.sleep(random.uniform(0.1, 0.3))

def drag_race():
    """直线加速模式：模拟换挡和加速"""
    print("--- 直线加速 (Drag Race) ---")
    
    current_speed = 0
    gear = 1
    max_gears = 3
    
    # 模拟加速过程
    while current_speed < 99:
        # 1. 计算转速 (RPM)
        # 这是一个简单的模拟算法：随着速度增加，转速增加，换挡后转速掉落
        if gear == 1:
            rpm_ratio = current_speed / 30.0 # 1挡极速30
        elif gear == 2:
            rpm_ratio = (current_speed - 30) / 30.0 # 2挡极速60
        else:
            rpm_ratio = (current_speed - 60) / 40.0 # 3挡极速100
            
        rpm_ratio = min(max(rpm_ratio, 0.2), 1.0) # 限制在 0.2 - 1.0 之间
        
        # 将转速映射到 6个点 (0-6)
        dots_count = int(rpm_ratio * 6)
        dots_mask = (1 << dots_count) - 1 # 比如 3 -> 0b111
        send("D", dots_mask)
        
        # 2. 显示速度
        send("T", int(current_speed))
        
        # 3. 换挡逻辑 (红线区)
        if rpm_ratio >= 0.95 and gear < max_gears:
            print(f"   -> 换挡! {gear}挡 -> {gear+1}挡")
            # 换挡特效：顿挫感
            send("S", 1) # 换挡提示灯(雪花)亮
            time.sleep(0.2) # 动力中断
            send("S", 0)
            gear += 1
            # 换挡后不用清零速度，但下一轮循环RPM会因公式自动掉落
        
        # 4. 涡轮介入 (高转速时雪花闪烁)
        if rpm_ratio > 0.7:
            send("S", random.choice([0, 1]))
        else:
            send("S", 0)

        # 5. 氮气消耗 (电池格)
        if current_speed > 60:
            send("B", 2) # 消耗中
        elif current_speed > 80:
            send("B", 1)
        
        # 加速递增
        acceleration = 1.5 if gear == 1 else (0.8 if gear == 2 else 0.4)
        current_speed += acceleration
        
        time.sleep(0.05) # 刷新率

    # 极速维持一会
    print("--- 达到极速 ---")
    send("T", 99)
    send("D", 0b111111) # 转速爆表
    send("S", 1) # 涡轮常亮
    send("B", 0) # 氮气耗尽
    
    # 闪烁警告 (过热)
    for _ in range(5):
        send("C", 1) # 摄氏度警告
        time.sleep(0.2)
        send("C", 0)
        time.sleep(0.2)

def cool_down():
    """刹车降温"""
    print("--- 减速刹车 ---")
    speed = 99
    while speed > 0:
        speed -= 4 # 刹车很快
        if speed < 0: speed = 0
        send("T", int(speed))
        
        # 转速随速度迅速下降
        dots = int((speed / 100.0) * 6)
        send("D", (1 << dots) - 1)
        send("S", 0)
        send("C", 0)
        time.sleep(0.05)
    
    send("D", 0)
    time.sleep(1)

# ================= 主程序循环 =================
if __name__ == "__main__":
    print("按 Ctrl+C 停止")
    try:
        while True:
            gauge_sweep()  # 1. 扫表
            idle_mode()    # 2. 怠速轰油门
            drag_race()    # 3. 直线加速
            cool_down()    # 4. 刹车
            time.sleep(1)
    except KeyboardInterrupt:
        send("T", 0) # 熄火
        send("D", 0)
        send("B", 0)
        send("FRAME", 0)
        ser.close()
        print("\n引擎已熄火")
