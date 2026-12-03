from machine import ADC
import time

fsr = ADC(26)
while True:
    print(fsr.read_u16())
    time.sleep(0.2)