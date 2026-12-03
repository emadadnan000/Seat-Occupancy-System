from machine import Pin, I2C
import time, struct

i2c = I2C(0, sda=Pin(4), scl=Pin(5), freq=100000)
ADDR = 0x0D
RANGE = 50

i2c.writeto_mem(ADDR, 0x0B, b'\x01')
i2c.writeto_mem(ADDR, 0x09, b'\x19')

def read_xyz():
    return struct.unpack('<hhh', i2c.readfrom_mem(ADDR, 0x00, 6))

base = read_xyz()

while True:
    cur = read_xyz()
    within = all(abs(cur[i] - base[i]) <= RANGE for i in range(3))
    if within:
        print("STILL", cur)
    else:
        print("MOVING", cur)
    base = cur          # new baseline every time
    time.sleep(0.2)