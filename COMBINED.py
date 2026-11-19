from machine import Pin, I2C
import time

# ---- Settings ----
PRESSURE_MIN = 20     # above this = something on seat
NEAR_CM = 100          # closer than this = person
BAG_LIMIT_S = 20      # use 20*60 for the real project
FAKE_PRESSURE = 50    # set to 0 to test "free"; replace when the FSR arrives

# ---- Ultrasonic ----
trig = Pin(3, Pin.OUT)
echo = Pin(2, Pin.IN)

# def distance_cm():
#     trig.low()
#     time.sleep_us(2)
#     trig.high()
#     time.sleep_us(10)
#     trig.low()
#     t = time.ticks_us()
#     while echo.value() == 0:
#         if time.ticks_diff(time.ticks_us(), t) > 30000:
#             return None
#     start = time.ticks_us()
#     while echo.value() == 1:
#         if time.ticks_diff(time.ticks_us(), start) > 30000:
#             return None
#     return time.ticks_diff(time.ticks_us(), start) * 0.0343 / 2

# def pressure():
#     return FAKE_PRESSURE

# ---- LCD ----
i2c = I2C(0, sda=Pin(4), scl=Pin(5), freq=100000)
ADDR = i2c.scan()[0]
print("LCD address:", hex(ADDR))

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
            self._send(0x80 | (0x40 * row), 0)
            s = s[:16]
            s = s + " " * (16 - len(s))
            for ch in s:
                self._send(ord(ch), 1)
                

lcd = LCD(i2c, ADDR)

# ---- Main loop ----
bag_since = None
while True:
    d = distance_cm()
    dist = 0 if d is None else d
    p = pressure()

    if p < PRESSURE_MIN:
        state, bag_since = "free", None
    elif dist <= 25:
        state, bag_since = "occupied", None
    else:
        if bag_since is None:
            bag_since = time.time()
        waited = time.time() - bag_since
        state = "alert" if waited >= BAG_LIMIT_S else "bag"

    if state == "free":
        lcd.show("Seat: FREE", "d=%dcm" % dist)
    elif state == "occupied":
        lcd.show("Seat: OCCUPIED", "d=%dcm" % dist)
    elif state == "bag":
        lcd.show("BAG ONLY", "d=%dcm" % dist)
    else:
        lcd.show("ALERT!", "Bag left too long")

    print(state, dist, p)
    time.sleep(1)