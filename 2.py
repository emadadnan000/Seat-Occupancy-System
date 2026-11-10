from machine import Pin
import time

echo = Pin(2, Pin.IN)

while True:
    print(echo.value())
    time.sleep(0.5)