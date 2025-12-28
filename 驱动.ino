#include <Arduino.h>

// ================= 硬件定义 =================
// 你的11个引脚顺序 (0-10)
const int PINS[] = {13, 12, 14, 27, 26, 25, 33, 32, 15, 4, 5};

// 逻辑定义
// 阳极列表 (控制笔画)
const int ANODES[] = {0, 1, 2, 3, 4, 5, 10};
// 阴极列表 (控制由谁亮) - 对应 JSON 中的 6, 7, 8, 9
const int CATHODE_DOTS = 6;
const int CATHODE_ICONS = 7;
const int CATHODE_ONES = 8;
const int CATHODE_TENS = 9;

// 数字 0-9 的段码表 (a,b,c,d,e,f,g 对应 Anode 0,1,2,3,4,5,10)
// 二进制位对应: 10, 5, 4, 3, 2, 1, 0 (g, f, e, d, c, b, a)
const byte DIGIT_MAP[] = {
    0b00111111, // 0
    0b00000110, // 1
    0b01011011, // 2
    0b01001111, // 3
    0b01100110, // 4
    0b01101101, // 5
    0b01111101, // 6
    0b00000111, // 7
    0b01111111, // 8
    0b01101111, // 9
    0b00000000  // Blank
};

// ================= 显示缓存 =================
// 我们需要存储每一组阴极对应的阳极状态
byte buffer_dots = 0;  // 控制 CATHODE_DOTS (Pin 6)
byte buffer_icons = 0; // 控制 CATHODE_ICONS (Pin 7)
byte buffer_ones = 0;  // 控制 CATHODE_ONES (Pin 8)
byte buffer_tens = 0;  // 控制 CATHODE_TENS (Pin 9)

void setup()
{
  Serial.begin(115200);
  Serial.setTimeout(10); // 串口读取超时设短一点，防卡顿

  // 初始化所有引脚
  for (int i = 0; i < 11; i++)
  {
    pinMode(PINS[i], OUTPUT);
    digitalWrite(PINS[i], LOW); // 默认全低
  }

  // 稍微闪一下表示开机
  delay(100);
}

// 辅助：设置某一组的状态
void setRow(int cathodeIdx, byte data)
{
  // 1. 先关闭所有阴极 (拉高? 不，阴极低电平有效，所以平时拉高)
  // 为防止鬼影，先全部复位
  for (int i = 0; i < 11; i++)
    pinMode(PINS[i], INPUT);

  // 2. 设置阳极 (根据 data 的位)
  // ANODES[] = {0, 1, 2, 3, 4, 5, 10}
  // bit 0 -> Anode 0, bit 6 -> Anode 10
  for (int i = 0; i < 7; i++)
  {
    if (data & (1 << i))
    {
      pinMode(PINS[ANODES[i]], OUTPUT);
      digitalWrite(PINS[ANODES[i]], HIGH);
    }
  }

  // 3. 激活当前阴极 (拉低)
  pinMode(PINS[cathodeIdx], OUTPUT);
  digitalWrite(PINS[cathodeIdx], LOW);
}

// ================= 主循环 =================
void loop()
{
  // --- 1. 串口接收指令 ---
  if (Serial.available() > 0)
  {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();
    parseCommand(cmd);
  }

  // --- 2. 屏幕刷新 (Multiplexing) ---
  // 极速循环扫描 4 个阴极

  // 阶段 1: 圆点 & 电池框(上)
  setRow(CATHODE_DOTS, buffer_dots);
  delayMicroseconds(2500); // 2.5ms

  // 阶段 2: 电池格 & 图标 & 电池框(下)
  setRow(CATHODE_ICONS, buffer_icons);
  delayMicroseconds(2500);

  // 阶段 3: 个位数字
  setRow(CATHODE_ONES, buffer_ones);
  delayMicroseconds(2500);

  // 阶段 4: 十位数字
  setRow(CATHODE_TENS, buffer_tens);
  delayMicroseconds(2500);
}

// ================= 指令解析 =================
// 协议格式: "CMD:VALUE"
// T:25   -> 温度设为25
// B:3    -> 电池设为3格 (0-4)
// F:1    -> 电池框开关
// S:1    -> 雪花开关
// C:1    -> °C开关
// D:63   -> 圆点掩码 (0-63 二进制控制6个点)
void parseCommand(String cmd)
{
  int split = cmd.indexOf(':');
  if (split == -1)
    return;

  String type = cmd.substring(0, split);
  int val = cmd.substring(split + 1).toInt();

  if (type == "T")
  { // 温度
    int tens = val / 10;
    int ones = val % 10;
    if (val < 10)
      tens = 10; // 10代表空白
    buffer_tens = DIGIT_MAP[tens];
    buffer_ones = DIGIT_MAP[ones];
  }
  else if (type == "B")
  { // 电池格 (0-4)
    // batt_1(0), batt_2(1), batt_3(2), batt_4(3) on Anodes 0,1,2,3
    byte mask = 0;
    if (val >= 1)
      mask |= (1 << 0);
    if (val >= 2)
      mask |= (1 << 1);
    if (val >= 3)
      mask |= (1 << 2);
    if (val >= 4)
      mask |= (1 << 3);
    // 保留 icons 里的其他位 (bit 4,5,6 是 frame, C, snow)
    buffer_icons = (buffer_icons & 0xF0) | mask;
  }
  else if (type == "FRAME")
  { // 电池框
    // 根据JSON: 4,7 is frame (Anode 4 on Cathode 7) -> bit 4
    // 同时也点亮 10,6 (Anode 10 on Cathode 6) -> bit 6
    if (val)
    {
      buffer_icons |= (1 << 4);
      buffer_dots |= (1 << 6);
    }
    else
    {
      buffer_icons &= ~(1 << 4);
      buffer_dots &= ~(1 << 6);
    }
  }
  else if (type == "S")
  { // 雪花 (Snow)
    // 10,7 is snow (Anode 10 on Cathode 7) -> bit 6 in ANODES array
    if (val)
      buffer_icons |= (1 << 6);
    else
      buffer_icons &= ~(1 << 6);
  }
  else if (type == "C")
  { // °C
    // 5,7 is C (Anode 5 on Cathode 7) -> bit 5
    if (val)
      buffer_icons |= (1 << 5);
    else
      buffer_icons &= ~(1 << 5);
  }
  else if (type == "D")
  { // Dots (圆点)
    // 0-5 on Cathode 6.
    // Data comes as 0-63 integer.
    // Preserve bit 6 (Frame part 2)
    byte currentFrame = buffer_dots & (1 << 6);
    // Reverse bits logic might be needed based on mapping order?
    // Let's assume Anode 0 = dot_6, Anode 5 = dot_1 based on JSON.
    buffer_dots = (val & 0x3F) | currentFrame;
  }
}
