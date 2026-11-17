from machine import Pin, I2C
import time

i2c = I2C(0, sda=Pin(4), scl=Pin(5), freq=100000)
print("I2C address:", [hex(a) for a in i2c.scan()])
ADDR = i2c.scan()[0]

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
        b = (nib << 4) | 0x08 | rs          # 0x08 = backlight on
        self.i2c.writeto(self.addr, bytes([b | 4]))
        time.sleep_us(50)
        self.i2c.writeto(self.addr, bytes([b & ~4]))
        time.sleep_us(50)

    def _send(self, v, rs):
        self._w4(v >> 4, rs)
        self._w4(v & 0x0F, rs)

    def show(self, line1, line2=""):
        for row, s in enumerate((line1, line2)):
            self._send(0x80 | (0x40 * row), 0)
            for ch in s[:16].ljust(16):
                self._send(ord(ch), 1)

lcd = LCD(i2c, ADDR)

def show_state(state, bag_s=0):
    if state == "free":
        lcd.show("Seat: FREE", "Come sit here")
    elif state == "occupied":
        lcd.show("Seat: OCCUPIED", "Person sitting")
    elif state == "bag":
        lcd.show("BAG ONLY", "Waiting %ds" % bag_s)
    else:
        lcd.show("ALERT!", "Bag left too long")

while True:
    for s in ("free", "occupied", "bag", "alert"):
        show_state(s, 5)
        time.sleep(2)