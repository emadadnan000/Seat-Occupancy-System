# Pico 2 W (MicroPython): FSR + HC-SR04 -> seat status -> JSON over Wi-Fi
import network, socket, time, json
from machine import Pin, ADC, time_pulse_us

SSID = "YOUR_WIFI"
PASSWORD = "YOUR_PASSWORD"

PRESSURE_MIN = 20      # 0-100, above this = something on seat (tune)
NEAR_CM = 60           # closer than this = person (tune)
BAG_LIMIT_S = 20 * 60  # set to 20 for testing

fsr = ADC(26)                      # GP26 / ADC0
trig = Pin(3, Pin.OUT)
echo = Pin(2, Pin.IN)              # use a voltage divider: HC-SR04 echo is 5 V
led = Pin(15, Pin.OUT)

def pressure():
    return round(fsr.read_u16() / 65535 * 100)

def distance_cm():
    trig.low(); time.sleep_us(2)
    trig.high(); time.sleep_us(10); trig.low()
    t = time_pulse_us(echo, 1, 30000)
    return 999 if t < 0 else round(t * 0.0343 / 2, 1)

def connect():
    w = network.WLAN(network.STA_IF)
    w.active(True)
    w.connect(SSID, PASSWORD)
    while not w.isconnected():
        time.sleep(0.5)
    print("IP:", w.ifconfig()[0])

connect()
srv = socket.socket()
srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
srv.bind(("0.0.0.0", 80))
srv.listen(2)
srv.settimeout(0.5)

state, bag_since, p, d = "free", None, 0, 999
last = 0
while True:
    if time.ticks_diff(time.ticks_ms(), last) > 2000:   # read every 2 s
        last = time.ticks_ms()
        p, d = pressure(), distance_cm()
        if p < PRESSURE_MIN:
            state, bag_since = "free", None
        elif d < NEAR_CM:
            state, bag_since = "occupied", None
        else:
            bag_since = bag_since or time.time()
            state = "alert" if time.time() - bag_since >= BAG_LIMIT_S else "occupied"
        led.value(1 if state == "alert" else 0)
        print(p, d, state)
    try:
        c, _ = srv.accept()
        c.recv(512)
        body = json.dumps({"seat": 1, "state": state, "pressure": p,
                           "distance": d,
                           "bag_s": 0 if not bag_since else time.time() - bag_since})
        c.send("HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
               "Access-Control-Allow-Origin: *\r\nConnection: close\r\n\r\n" + body)
        c.close()
    except OSError:
        pass
