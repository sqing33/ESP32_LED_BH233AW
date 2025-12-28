# BH233AW 圆形 LED 屏幕逆向工程

**项目目标**：驱动一块拆机/库存的无资料圆形数码管屏幕（型号 BH233AW）。
**核心硬件**：ESP32
**开发环境**：Arduino IDE + Python

---

## 第一阶段：硬件识别与分析

- **外观**：圆形黑色面板，直径约 25-30mm。
- **显示内容**：

  - 中央：两位 7 段数码管（88）。
  - 顶部：6 个圆点（通常用于风扇转速或装饰）。
  - 底部：电池图标（外框 + 4 格电量）。
  - 右侧：°C 符号和 ❄️ (雪花/制冷) 图标。

- **接口**：背面有两排引脚，数量为 **6 + 5** (共 11 Pin)。

---

## 第二阶段：硬件准备与接线

ESP32 的 GPIO 34, 35, 36, 39 是仅输入引脚 (Input Only)，无法输出电流，**严禁使用**。

| 屏幕引脚 (Pin Index) | ESP32 GPIO | 备注                     |
| -------------------- | ---------- | ------------------------ |
| **Pin 0**            | **D13**    |                          |
| **Pin 1**            | **D12**    |                          |
| **Pin 2**            | **D14**    |                          |
| **Pin 3**            | **D27**    |                          |
| **Pin 4**            | **D26**    |                          |
| **Pin 5**            | **D25**    |                          |
| **Pin 6**            | **D33**    | **公共阴极 A**(圆点)     |
| **Pin 7**            | **D32**    | **公共阴极 B**(图标)     |
| **Pin 8**            | **D15**    | **公共阴极 C**(个位数字) |
| **Pin 9**            | **D4**     | **公共阴极 D**(十位数字) |
| **Pin 10**           | **D5**     |                          |

---

## 第三阶段：逆向测绘（寻找引脚定义）

### 3.1 测绘原理

**ESP32 端**：轮询所有引脚组合（A 正 B 负），如果有电流通路，屏幕上某个段会亮。

```ino
#include <Arduino.h>

// 你的11个引脚定义 (请确保和实际接线一致)
// 对应顺序: Pin 1 到 Pin 11
const int PINS[] = {13, 12, 14, 27, 26, 25, 33, 32, 15, 4, 5};
const int PIN_COUNT = 11;

void setup()
{
  Serial.begin(115200);
  // 初始化所有引脚为输入（高阻态）
  for (int i = 0; i < PIN_COUNT; i++)
  {
    pinMode(PINS[i], INPUT);
  }
}

void loop()
{
  if (Serial.available() > 0)
  {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();

    // 指令格式: "anode_index,cathode_index" (例如 "0,1")
    // 如果收到 "RESET" 则全灭
    if (cmd == "RESET")
    {
      resetPins();
      Serial.println("OK:RESET");
    }
    else
    {
      int commaIndex = cmd.indexOf(',');
      if (commaIndex > 0)
      {
        int anodeIdx = cmd.substring(0, commaIndex).toInt();
        int cathodeIdx = cmd.substring(commaIndex + 1).toInt();

        if (anodeIdx >= 0 && anodeIdx < PIN_COUNT && cathodeIdx >= 0 && cathodeIdx < PIN_COUNT)
        {
          lightUp(anodeIdx, cathodeIdx);
          Serial.printf("OK:%d->%d\n", anodeIdx + 1, cathodeIdx + 1);
        }
      }
    }
  }
}

void resetPins()
{
  for (int i = 0; i < PIN_COUNT; i++)
  {
    pinMode(PINS[i], INPUT);
  }
}

void lightUp(int anodeIdx, int cathodeIdx)
{
  resetPins(); // 先清除状态

  // 设置阳极
  pinMode(PINS[anodeIdx], OUTPUT);
  digitalWrite(PINS[anodeIdx], HIGH);

  // 设置阴极
  pinMode(PINS[cathodeIdx], OUTPUT);
  digitalWrite(PINS[cathodeIdx], LOW);
}
```

**Web 端**：在网页上显示一个虚拟屏幕，人眼观察实物亮什么，鼠标就点网页上对应的位置。

```python
import time
import json
import serial
import threading
from flask import Flask, render_template_string, request, jsonify

# ================= 配置区域 =================
# 请修改为您的 ESP32 串口号
SERIAL_PORT = 'COM3'  # Windows 示例
# SERIAL_PORT = '/dev/ttyUSB0'  # Mac/Linux 示例
BAUD_RATE = 115200
PIN_COUNT = 11
# ===========================================

app = Flask(__name__)
ser = None
current_anode = -1
current_cathode = -1

# 尝试连接串口
try:
    ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=1)
    time.sleep(2) # 等待ESP32重启
    print(f"成功连接到 {SERIAL_PORT}")
except Exception as e:
    print(f"串口连接失败: {e}")
    print("请检查串口号设置，并未被其他程序占用。")

# 生成所有可能的组合
combinations = []
for i in range(PIN_COUNT):
    for j in range(PIN_COUNT):
        if i != j:
            combinations.append((i, j))

# 存储结果
mapping_results = {}

def send_to_esp(anode, cathode):
    if ser and ser.is_open:
        cmd = f"{anode},{cathode}\n"
        ser.write(cmd.encode())
        print(f"发送指令: Pin{anode+1} (+) -> Pin{cathode+1} (-)")

# ================= HTML 模板 (已更新 SVG 布局) =================
HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="zh">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>BH233AW 屏幕映射工具</title>
    <style>
        body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background-color: #1e1e1e; color: #eee; text-align: center; }
        .container { display: flex; flex-direction: column; align-items: center; margin-top: 20px; }

        /* 模拟屏幕外观 */
        .screen-mockup {
            width: 360px; height: 360px;
            background: #000;
            border-radius: 50%;
            border: 8px solid #333;
            position: relative;
            margin: 20px;
            box-shadow: 0 0 30px rgba(0,0,0,0.9);
            display: flex;
            justify-content: center;
            align-items: center;
        }

        /* SVG 交互样式 */
        svg { width: 90%; height: 90%; overflow: visible;}
        .segment { fill: #2a2a2a; cursor: pointer; transition: all 0.1s; stroke: #111; stroke-width: 0.5px;}
        .segment:hover { fill: #555; stroke: #fff;}
        /* 选中/点亮状态 */
        .segment.active { fill: #00ff00; filter: drop-shadow(0 0 8px #00ff00); stroke: none;}
        /* 已记录状态 */
        .segment.mapped { fill: #ffffff; opacity: 0.3; pointer-events: none; stroke: none;}

        /* 控制区 */
        .controls { background: #2d2d2d; padding: 20px; border-radius: 15px; width: 340px; box-shadow: 0 4px 10px rgba(0,0,0,0.3); }
        .status-display { font-size: 1.1em; margin-bottom: 15px; color: #4db8ff; font-family: monospace;}

        button { padding: 12px 24px; font-size: 16px; cursor: pointer; background: #007bff; color: white; border: none; border-radius: 6px; transition: background 0.2s;}
        button:hover { background: #0056b3; }
        button:disabled { background: #555; cursor: not-allowed; }

        .log-area { width: 340px; height: 120px; background: #111; border: 1px solid #444; margin-top: 15px; overflow-y: auto; text-align: left; padding: 10px; font-family: monospace; font-size: 12px; color: #0f0;}

        .hint { font-size: 12px; color: #aaa; margin-top: 8px;}
    </style>
</head>
<body>

    <div class="container">
        <h2>BH233AW 逆向助手</h2>

        <div class="controls">
            <div id="status" class="status-display">准备就绪 - 等待开始</div>
            <button id="btnNext" onclick="nextCombination()">测试下一组 (Next)</button>
            <div class="hint">点击按钮 -> 观察实物 -> 点击下方对应亮起的块</div>
        </div>

        <div class="screen-mockup">
            <svg viewBox="0 0 200 200" id="led-svg">

                <!-- ====== 1. 顶部圆点 (6个, 弧形排列) ====== -->
                <!-- 从左到右 -->
                <circle id="dot_1" cx="45" cy="50" r="5" class="segment" onclick="mapSegment(this.id)"/>
                <circle id="dot_2" cx="60" cy="40" r="5" class="segment" onclick="mapSegment(this.id)"/>
                <circle id="dot_3" cx="78" cy="34" r="5" class="segment" onclick="mapSegment(this.id)"/>
                <circle id="dot_4" cx="98" cy="32" r="5" class="segment" onclick="mapSegment(this.id)"/>
                <circle id="dot_5" cx="118" cy="34" r="5" class="segment" onclick="mapSegment(this.id)"/>
                <circle id="dot_6" cx="136" cy="40" r="5" class="segment" onclick="mapSegment(this.id)"/>

                <!-- ====== 2. 中间大数字 (88) ====== -->

                <!-- 十位数字 (左边) -->
                <g transform="translate(50, 65) scale(0.8)">
                    <path id="digit1_a" d="M10 0 L40 0 L45 5 L40 10 L10 10 L5 5 Z" class="segment" onclick="mapSegment(this.id)"/> <!-- 上 -->
                    <path id="digit1_f" d="M5 5 L10 10 L10 40 L5 45 L0 40 L0 10 Z" class="segment" onclick="mapSegment(this.id)"/> <!-- 左上 -->
                    <path id="digit1_b" d="M45 5 L50 10 L50 40 L45 45 L40 40 L40 10 Z" class="segment" onclick="mapSegment(this.id)"/> <!-- 右上 -->
                    <path id="digit1_g" d="M5 45 L10 40 L40 40 L45 45 L40 50 L10 50 Z" class="segment" onclick="mapSegment(this.id)"/> <!-- 中 -->
                    <path id="digit1_e" d="M5 45 L10 50 L10 80 L5 85 L0 80 L0 50 Z" class="segment" onclick="mapSegment(this.id)"/> <!-- 左下 -->
                    <path id="digit1_c" d="M45 45 L50 50 L50 80 L45 85 L40 80 L40 50 Z" class="segment" onclick="mapSegment(this.id)"/> <!-- 右下 -->
                    <path id="digit1_d" d="M10 80 L40 80 L45 85 L40 90 L10 90 L5 85 Z" class="segment" onclick="mapSegment(this.id)"/> <!-- 下 -->
                </g>

                <!-- 个位数字 (右边) -->
                <g transform="translate(100, 65) scale(0.8)">
                    <path id="digit2_a" d="M10 0 L40 0 L45 5 L40 10 L10 10 L5 5 Z" class="segment" onclick="mapSegment(this.id)"/>
                    <path id="digit2_f" d="M5 5 L10 10 L10 40 L5 45 L0 40 L0 10 Z" class="segment" onclick="mapSegment(this.id)"/>
                    <path id="digit2_b" d="M45 5 L50 10 L50 40 L45 45 L40 40 L40 10 Z" class="segment" onclick="mapSegment(this.id)"/>
                    <path id="digit2_g" d="M5 45 L10 40 L40 40 L45 45 L40 50 L10 50 Z" class="segment" onclick="mapSegment(this.id)"/>
                    <path id="digit2_e" d="M5 45 L10 50 L10 80 L5 85 L0 80 L0 50 Z" class="segment" onclick="mapSegment(this.id)"/>
                    <path id="digit2_c" d="M45 45 L50 50 L50 80 L45 85 L40 80 L40 50 Z" class="segment" onclick="mapSegment(this.id)"/>
                    <path id="digit2_d" d="M10 80 L40 80 L45 85 L40 90 L10 90 L5 85 Z" class="segment" onclick="mapSegment(this.id)"/>
                </g>

                <!-- ====== 3. 右侧图标 ====== -->
                <!-- 摄氏度 -->
                <text id="icon_c" x="145" y="75" font-size="18" font-weight="bold" fill="#2a2a2a" class="segment" onclick="mapSegment(this.id)" style="font-family: Arial;">°C</text>

                <!-- 雪花 -->
                <path id="icon_snow" d="M155,100 L155,120 M145,110 L165,110 M148,103 L162,117 M162,103 L148,117" stroke="#2a2a2a" stroke-width="3" fill="none" class="segment" onclick="mapSegment(this.id)" />

                <!-- ====== 4. 底部电池 ====== -->
                <!-- 电池外框 -->
                <rect id="batt_frame" x="75" y="150" width="50" height="20" rx="2" fill="none" stroke="#2a2a2a" stroke-width="3" class="segment" onclick="mapSegment(this.id)" style="pointer-events:all;"/>
                <!-- 电池正极头 -->
                <rect x="126" y="155" width="4" height="10" fill="#2a2a2a" />

                <!-- 电量格 (4格) -->
                <rect id="batt_1" x="79" y="154" width="8" height="12" class="segment" onclick="mapSegment(this.id)"/>
                <rect id="batt_2" x="90" y="154" width="8" height="12" class="segment" onclick="mapSegment(this.id)"/>
                <rect id="batt_3" x="101" y="154" width="8" height="12" class="segment" onclick="mapSegment(this.id)"/>
                <rect id="batt_4" x="112" y="154" width="8" height="12" class="segment" onclick="mapSegment(this.id)"/>

            </svg>
        </div>

        <div class="log-area" id="log"></div>
        <button onclick="downloadMapping()" style="background:#28a745; margin-top:10px; width: 340px;">下载映射表 (JSON)</button>
    </div>

    <script>
        let currentAnode = -1;
        let currentCathode = -1;

        async function nextCombination() {
            document.getElementById('btnNext').disabled = true;
            document.getElementById('btnNext').innerText = "测试中...";

            try {
                const response = await fetch('/next_pin');
                const data = await response.json();

                if (data.done) {
                    document.getElementById('status').innerText = "✅ 所有组合测试完毕！";
                    alert("恭喜！所有引脚组合已遍历完成。请下载 JSON 文件。");
                    return;
                }

                currentAnode = data.anode;
                currentCathode = data.cathode;

                // 更新UI
                document.getElementById('status').innerHTML =
                    `正极 (+): <span style="color:#ff4d4d">Pin ${currentAnode + 1}</span> &nbsp;&nbsp;
                     负极 (-): <span style="color:#4dff4d">Pin ${currentCathode + 1}</span>`;

                document.getElementById('btnNext').disabled = false;
                document.getElementById('btnNext').innerText = "测试下一组 (Next)";

            } catch (e) {
                console.error(e);
                document.getElementById('status').innerText = "❌ 连接中断，请检查后台";
                document.getElementById('btnNext').disabled = false;
            }
        }

        async function mapSegment(segmentId) {
            if (currentAnode === -1) {
                alert("请先点击蓝色按钮开始测试！");
                return;
            }

            const el = document.getElementById(segmentId);
            // 视觉效果：先变绿，然后变白半透明（表示已记录）
            el.classList.add('active');

            // 发送数据
            const payload = {
                anode: currentAnode,
                cathode: currentCathode,
                segment: segmentId
            };

            const response = await fetch('/save_mapping', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify(payload)
            });

            // 稍后移除高亮，添加已映射标记
            setTimeout(() => {
                el.classList.remove('active');
                el.classList.add('mapped');
            }, 300);

            // 日志
            const logDiv = document.getElementById('log');
            const newLine = document.createElement('div');
            newLine.innerText = `[OK] Pin${currentAnode+1} -> Pin${currentCathode+1} : ${segmentId}`;
            logDiv.insertBefore(newLine, logDiv.firstChild);
        }

        function downloadMapping() {
            window.location.href = "/download";
        }
    </script>
</body>
</html>
"""

# 全局索引
combo_index = -1

@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE)

@app.route('/next_pin')
def next_pin():
    global combo_index, current_anode, current_cathode
    combo_index += 1

    if combo_index >= len(combinations):
        return jsonify({'done': True})

    anode, cathode = combinations[combo_index]
    current_anode = anode
    current_cathode = cathode

    send_to_esp(anode, cathode)

    return jsonify({'anode': anode, 'cathode': cathode, 'done': False})

@app.route('/save_mapping', methods=['POST'])
def save_mapping():
    data = request.json
    # 保存格式： "2,5": "digit1_a" (代表Pin3正，Pin6负 -> 十位的上横)
    key = f"{data['anode']},{data['cathode']}"
    mapping_results[key] = data['segment']
    return jsonify({'status': 'ok'})

@app.route('/download')
def download():
    json_str = json.dumps(mapping_results, indent=2)
    return app.response_class(
        json_str,
        mimetype='application/json',
        headers={'Content-Disposition': 'attachment;filename=bh233aw_mapping.json'}
    )

if __name__ == '__main__':
    print("==============================================")
    print(f"1. 请确保 ESP32 已烧录代码并连接到 {SERIAL_PORT}")
    print("2. 浏览器打开: http://127.0.0.1:5000")
    print("==============================================")
    app.run(debug=False, port=5000)
```

![2](https://img1.pixhost.to/images/11220/675798477_2.png)
![1](https://img1.pixhost.to/images/11220/675798486_1.png)

**结果**：生成一份 JSON 映射表。

### 3.2 最终测绘结果 (JSON)

经过测绘，我们得到了如下核心数据：

```json
{
  "0,6": "dot_6",
  "0,7": "batt_1",
  "0,8": "digit2_a",
  "0,9": "digit1_a",
  "1,6": "dot_5",
  "1,7": "batt_2",
  "1,8": "digit2_b",
  "1,9": "digit1_b",
  "2,6": "dot_4",
  "2,7": "batt_3",
  "2,8": "digit2_c",
  "2,9": "digit1_c",
  "3,6": "dot_3",
  "3,7": "batt_4",
  "3,8": "digit2_d",
  "3,9": "digit1_d",
  "4,6": "dot_2",
  "4,7": "batt_frame",
  "4,8": "digit2_e",
  "4,9": "digit1_e",
  "5,6": "dot_1",
  "5,7": "icon_c",
  "5,8": "digit2_f",
  "5,9": "digit1_f",
  "10,6": "batt_frame",
  "10,7": "icon_snow",
  "10,8": "digit2_g",
  "10,9": "digit1_g"
}
```

```
{
  "公共阴极组": {
    "Pin 6 (D33)": ["圆点1-6", "电池框部分"],
    "Pin 7 (D32)": ["电池格1-4", "雪花", "°C", "电池框部分"],
    "Pin 8 (D15)": ["个位数字的 a-g 段"],
    "Pin 9 (D4)":  ["十位数字的 a-g 段"]
  },
  "阳极段": ["Pin 0", "Pin 1", "Pin 2", "Pin 3", "Pin 4", "Pin 5", "Pin 10"]
}

```

---

## 第四阶段：数据分析与矩阵重构

根据测绘结果，我们解构出屏幕的内部电路矩阵为 **7 行 (Anodes) x 4 列 (Cathodes)** 。

- **扫描逻辑**：

  - 这是一个 **共阴极** 结构（或者为了方便驱动，我们按共阴极逻辑编写）。
  - 我们需要快速循环拉低 **Pin 6, 7, 8, 9** (作为阴极)，同时在 **Pin 0-5, 10** (作为阳极) 输出对应的高电平。
  - 利用**视觉暂留**效应，实现全屏显示。

---

## 第五阶段：编写底层驱动

```
#include <Arduino.h>

// 你的11个引脚定义 (请确保和实际接线一致)
// 对应顺序: Pin 1 到 Pin 11
const int PINS[] = {13, 12, 14, 27, 26, 25, 33, 32, 15, 4, 5};
const int PIN_COUNT = 11;

void setup() {
  Serial.begin(115200);
  // 初始化所有引脚为输入（高阻态）
  for (int i = 0; i < PIN_COUNT; i++) {
    pinMode(PINS[i], INPUT);
  }
}

void loop() {
  if (Serial.available() > 0) {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();

    // 指令格式: "anode_index,cathode_index" (例如 "0,1")
    // 如果收到 "RESET" 则全灭
    if (cmd == "RESET") {
      resetPins();
      Serial.println("OK:RESET");
    } else {
      int commaIndex = cmd.indexOf(',');
      if (commaIndex > 0) {
        int anodeIdx = cmd.substring(0, commaIndex).toInt();
        int cathodeIdx = cmd.substring(commaIndex + 1).toInt();

        if (anodeIdx >= 0 && anodeIdx < PIN_COUNT && cathodeIdx >= 0 && cathodeIdx < PIN_COUNT) {
          lightUp(anodeIdx, cathodeIdx);
          Serial.printf("OK:%d->%d\n", anodeIdx + 1, cathodeIdx + 1);
        }
      }
    }
  }
}

void resetPins() {
  for (int i = 0; i < PIN_COUNT; i++) {
    pinMode(PINS[i], INPUT);
  }
}

void lightUp(int anodeIdx, int cathodeIdx) {
  resetPins(); // 先清除状态

  // 设置阳极
  pinMode(PINS[anodeIdx], OUTPUT);
  digitalWrite(PINS[anodeIdx], HIGH);

  // 设置阴极
  pinMode(PINS[cathodeIdx], OUTPUT);
  digitalWrite(PINS[cathodeIdx], LOW);
}
```

---

## 第六阶段：编写上位机控制

使用 Python 脚本，通过 USB 串口发送指令，模拟效果。

```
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
```
