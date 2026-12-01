from machine import Pin, I2C, ADC
import time, struct, json, network, socket, urequests

# ---------- Wi-Fi ----------
SSID = "HU-AltStdev"
PASSWORD = "0r!!A!!487St"
FIREBASE_URL = "https://iece-lab-default-rtdb.asia-southeast1.firebasedatabase.app/seat1.json"

# ---------- Settings ----------
STILL_BUFFER_S = 10        # after movement, stay OCCUPIED this long (use 90 for real)
PRESSURE_MIN = 2          # weight present at or above this
PRESSURE_OFF = 1          # weight gone below this
MAG_RANGE = 50             # magnetometer change that counts as movement
WINDOW = 3                 # readings (0.5 s each) = 3 s delay for movement
MIN_HITS = 2               # movement readings in the window = moving
BAG_LIMIT_S = 20 * 60      # bag this long = LED blinks (use 60 for testing)

LCD_ADDR = 0x27
MAG_ADDR = 0xd

# ---------- Hardware ----------
i2c = I2C(1, sda=Pin(2), scl=Pin(3), freq=100000)
fsr = ADC(26)
led = Pin(15, Pin.OUT)

# ---------- Magnetometer (QMC5883L) ----------
i2c.writeto_mem(MAG_ADDR, 0x0B, b'\x01')
i2c.writeto_mem(MAG_ADDR, 0x09, b'\x19')

def read_xyz():
    return struct.unpack('<hhh', i2c.readfrom_mem(MAG_ADDR, 0x00, 6))

def pressure():
    return round(fsr.read_u16() / 65535 * 1000)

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

# ---------- Wi-Fi server ----------
srv = None
lcd.show("Connecting WiFi", "")
wlan = network.WLAN(network.STA_IF)
wlan.active(True)
wlan.connect(SSID, PASSWORD)
for _ in range(40):
    if wlan.isconnected():
        break
    time.sleep(0.5)
if wlan.isconnected():
    ip = wlan.ifconfig()[0]
    print("IP:", ip)
    lcd.show("IP address:", ip)
    time.sleep(3)
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("0.0.0.0", 80))
    srv.listen(2)
    srv.settimeout(0.1)
else:
    print("WiFi failed, running without it")

# ---------- Main loop ----------
TITLES = {"free": "Seat: FREE", "occupied": "Seat: OCCUPIED", "bag": "Seat: BAG"}

hits = []
prev = read_xyz()
last_move = None
bag_since = None
last_tick = 0
last_fb = 0
shown = None
state, p, active, bag_alert, bag_s = "free", 0, False, False, 0
has_weight = False

while True:
    if time.ticks_diff(time.ticks_ms(), last_tick) >= 100:
        last_tick = time.ticks_ms()
        now = time.time()

        # Pressure: no weight = FREE immediately (no delay)
        p = pressure()
        if has_weight and p < PRESSURE_OFF:
            has_weight = False
        elif not has_weight and p >= PRESSURE_MIN:
            has_weight = True

        # Magnetometer: the only delayed part (3 s window)
        cur = read_xyz()
        moved = any(abs(cur[i] - prev[i]) > MAG_RANGE for i in range(3))
        prev = cur
        hits.append(1 if moved else 0)
        if len(hits) > WINDOW:
            hits.pop(0)
        active = sum(hits) >= MIN_HITS

        # Decision
        if not has_weight:
            state = "free"
            last_move = None
        else:
            if active:
                last_move = now
            if last_move is not None and now - last_move < STILL_BUFFER_S:
                state = "occupied"
            else:
                state = "bag"

        # Bag timer and LED
        if state == "bag":
            if bag_since is None:
                bag_since = now
            bag_s = now - bag_since
        else:
            bag_since, bag_s = None, 0
        bag_alert = bag_s >= BAG_LIMIT_S
        if bag_alert:
            led.toggle()
        else:
            led.value(0)

        text = (TITLES[state], "p=%d %s" % (p, "MOVING" if active else "STILL"))
        if text != shown:
            lcd.show(*text)
            shown = text

        print(state, "p=%d" % p, "hits=%d" % sum(hits), "bag_s=%d" % bag_s)

        if wlan.isconnected() and time.ticks_diff(time.ticks_ms(), last_fb) >= 2000:
            last_fb = time.ticks_ms()
            try:
                fb_body = json.dumps({"seat": 0 if state == "free" else 1,
                                      "bag": 1 if state == "bag" else 0,
                                      "pressure": p,
                                      "bag_s": int(bag_s),
                                      "alert": 1 if bag_alert else 0})
                r = urequests.put(FIREBASE_URL, data=fb_body,
                                  headers={"Content-Type": "application/json"})
                r.close()
            except Exception as e:
                print("Firebase error:", e)

    # Answer dashboard requests
    if srv:
        try:
            c, _ = srv.accept()
            c.recv(512)
            body = json.dumps({"seat": 0 if state == "free" else 1,
                               "bag": 1 if state == "bag" else 0,
                               "pressure": p,
                               "bag_s": int(bag_s),
                               "alert": 1 if bag_alert else 0})
            c.send("HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
                   "Access-Control-Allow-Origin: *\r\nConnection: close\r\n\r\n" + body)
            c.close()
        except OSError:
            pass

    time.sleep_ms(20)