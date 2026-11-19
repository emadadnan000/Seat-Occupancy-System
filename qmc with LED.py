from machine import Pin, I2C
import time, struct

RANGE = 50

i2c = I2C(0, sda=Pin(4), scl=Pin(5), freq=100000)
LCD_ADDR = 0x27
MAG_ADDR = 0x0D

# ---- Magnetometer (QMC5883L) ----
i2c.writeto_mem(MAG_ADDR, 0x0B, b'\x01')
i2c.writeto_mem(MAG_ADDR, 0x09, b'\x19')

def read_xyz():
    return struct.unpack('<hhh', i2c.readfrom_mem(MAG_ADDR, 0x00, 6))

# ---- LCD ----
class LCD:
    def __init__(self, i2c, addr):
        self.i2c, self.addr = i2c, addr
        time.sleep_ms(50)
        for n in (3, 3, 3, 2):
            self._w4(n, 0)
            time.sleep_ms(5)
        for c in (0x28, 0x0C, 0x06, 0x01):
            self._send(c, 0)
        time.sleep_ms(2)

    def _w4(self, nib, rs):
        b = (nib << 4) | 0x08 | rs
        self.i2c.writeto(self.addr, bytes([b | 4]))
        time.sleep_us(50)
        self.i2c.writeto(self.addr, bytes([b & ~4]))
        time.sleep_us(50)

    def _send(self, v, rs):
        self._w4(v >> 4, rs)
        self._w4(v & 0x0F, rs)

    def show(self, line1, line2=""):
        for row, s in enumerate((line1, line2)):
            s = s[:16]
            s = s + " " * (16 - len(s))
            self._send(0x80 | (0x40 * row), 0)
            for ch in s:
                self._send(ord(ch), 1)

lcd = LCD(i2c, LCD_ADDR)

# ---- Main loop ----
base = read_xyz()
last = None
while True:
    cur = read_xyz()
    moving = any(abs(cur[i] - base[i]) > RANGE for i in range(3))
    base = cur
    state = "MOVING" if moving else "STILL"
    if state != last:
        lcd.show("Chair:", state)
        last = state
    print(state, cur)
    time.sleep(0.2)