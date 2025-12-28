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
