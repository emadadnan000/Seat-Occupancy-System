from machine import Pin, I2C, ADC
import time, struct, json

# ---------- Settings ----------
ENABLE_WIFI = False        # set True after the sensors work
SSID = "HU-AltStdev"
PASSWORD = "0r!!A!!487St"

PRESSURE_MIN = 20          # 0-100, above this = something on seat
FSR_SPREAD = 5             # pressure wobble that counts as a person
MAG_RANGE = 50             # magnetometer change that counts as motion
QUIET_S = 30               # no activity this long = BAG ONLY
BAG_LIMIT_S = 20 * 60      # then ALERT (use 60 for testing)

LCD_ADDR = 0x27
MAG_ADDR = 0x0D

# ---------- Hardware ----------
i2c = I2C(0, sda=Pin(4), scl=Pin(5), freq=100000)
fsr = ADC(26)
led = Pin(15, Pin.OUT)

# ---------- Magnetometer (QMC5883L) ----------
i2c.writeto_mem(MAG_ADDR, 0x0B, b'\x01')
i2c.writeto_mem(MAG_ADDR, 0x09, b'\x19')

def read_xyz():
    return struct.unpack('<hhh', i2c.readfrom_mem(MAG_ADDR, 0x00, 6))

def pressure():
    return round(fsr.read_u16() / 65535 * 100)

# ---------- LCD ----------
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

# ---------- Wi-Fi JSON server (optional) ----------
srv = None
if ENABLE_WIFI:
    import network, socket
    w = network.WLAN(network.STA_IF)
    w.active(True)
    w.connect(SSID, PASSWORD)
    for _ in range(30):
        if w.isconnected():
            break
        time.sleep(0.5)
    print("IP:", w.ifconfig()[0])
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("0.0.0.0", 80))
    srv.listen(2)
    srv.settimeout(0.1)

# ---------- Main loop ----------
TITLES = {"free": "Seat: FREE", "occupied": "Seat: OCCUPIED",
          "bag": "BAG ONLY", "alert": "ALERT!"}

hist = []
prev = read_xyz()
last_active = time.time()
last_tick = 0
shown = None
state, p, active, quiet = "free", 0, False, 0

while True:
    # print("start")
    if time.ticks_diff(time.ticks_ms(), last_tick) >= 500:
        last_tick = time.ticks_ms()

        p = pressure()
        hist.append(p)
        if len(hist) > 15:
            hist.pop(0)
        spread = max(hist) - min(hist)

        cur = read_xyz()
        mag_moving = any(abs(cur[i] - prev[i]) > MAG_RANGE for i in range(3))
        prev = cur

        active = mag_moving or spread > FSR_SPREAD
        now = time.time()

        if p < PRESSURE_MIN and not mag_moving:
            # Nothing on seat and no magnetic movement → truly FREE
            state = "free"
            last_active = now
            quiet = 0
        elif p >= PRESSURE_MIN and mag_moving:
            # Pressure detected AND chair/person is moving → OCCUPIED
            state = "occupied"
            last_active = now
            quiet = 0
        elif p >= PRESSURE_MIN and not mag_moving:
            # Pressure detected but NO movement → likely a BAG left behind
            quiet = now - last_active
            if quiet < BAG_LIMIT_S:
                state = "bag"
            else:
                state = "alert"
        else:
            # mag_moving but no pressure (chair nudged but empty) → FREE
            state = "free"
            last_active = now
            quiet = 0

        if state == "alert":
            led.toggle()
        else:
            led.value(0)

        text = (TITLES[state], "p=%d %s" % (p, "MOVING" if active else "STILL"))
        if text != shown:
            lcd.show(*text)
            shown = text

        print(state, "p=%d" % p, "spread=%d" % spread, "mag_moving=%s" % mag_moving)

    if srv:
        try:
            c, _ = srv.accept()
            c.recv(512)
            body = json.dumps({"seat": 1, "state": state, "pressure": p,
                               "moving": active, "quiet_s": int(quiet)})
            c.send("HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
                   "Access-Control-Allow-Origin: *\r\nConnection: close\r\n\r\n" + body)
            c.close()
        except OSError:
            pass
    time.sleep_ms(20)