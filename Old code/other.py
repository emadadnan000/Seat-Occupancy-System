from machine import Pin, I2C

i2c = I2C(0, sda=Pin(4), scl=Pin(5), freq=100000)
i2c.writeto_mem(0x0D, 0x0B, b'\x01')
print(i2c.readfrom_mem(0x0D, 0x00, 6))