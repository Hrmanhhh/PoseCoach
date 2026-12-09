// PoseCoach LED matrix: Python (camera pose on the board) sends the rep count and the depth bar.
// Bottom row = how deep the current rep is; full row = target depth reached.

#include <Arduino_RouterBridge.h>
#include <Arduino_LED_Matrix.h>

const int W = 13, H = 8;

// 3x5 digits, one row per byte, bit 2 = left pixel
const uint8_t FONT[10][5] = {
  {7,5,5,5,7}, {2,6,2,2,7}, {7,1,7,4,7}, {7,1,7,1,7}, {5,5,7,1,1},
  {7,4,7,1,7}, {7,4,7,5,7}, {7,1,1,1,1}, {7,5,7,5,7}, {7,5,7,1,7},
};

Arduino_LED_Matrix matrix;

// Set by Python over the Bridge (Bridge thread), drawn in loop()
volatile int reps = 0, bar = 0;
volatile bool dirty = true;

void show(int r, int b) {
  reps = r;
  bar = b;
  dirty = true;
}

void draw() {
  uint8_t f[W * H] = {0};
  char s[4];
  int n = snprintf(s, sizeof(s), "%d", reps % 1000);
  int x0 = (W - (n * 4 - 1)) / 2;
  for (int i = 0; i < n; i++)
    for (int r = 0; r < 5; r++)
      for (int c = 0; c < 3; c++)
        if (FONT[s[i] - '0'][r] & (4 >> c)) f[(r + 1) * W + x0 + i * 4 + c] = 7;
  for (int c = 0; c < bar && c < W; c++) f[7 * W + c] = 3;
  matrix.draw(f);
}

void setup() {
  Bridge.begin();
  matrix.begin();
  matrix.setGrayscaleBits(3);  // brightness 0..7
  Bridge.provide("show", show);
}

void loop() {
  if (dirty) { dirty = false; draw(); }
  delay(20);
}
