"""ESP32를 USB 신호선(RTS)으로 한 번 다시 시작시킴 = EN 버튼을 누른 것과 같음.

왜: 전기를 새로 넣은 뒤(Pi를 껐다 켜거나 USB를 새로 꽂은 뒤) 처음 에이전트를 켜면 연결이 안 됨(12/13에 두 번 중 두 번).
    다시 시작시킨 뒤에는 매번 1~5초 만에 붙음. 정확한 원인은 미확인(포트를 여는 순간 리셋선이 흔들려 멈춘 것으로 추측).
쓰기: python3 esp32_reset.py /dev/ttyUSB0   (에이전트를 끈 상태에서)
"""
import sys
import time

import serial

s = serial.Serial()
s.port, s.baudrate = sys.argv[1], 921600
s.dtr = s.rts = False
s.open()
s.rts = True
time.sleep(0.15)
s.rts = False
s.close()
time.sleep(1.5)
