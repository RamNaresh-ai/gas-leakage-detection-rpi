#!/usr/bin/env python3
"""
Gas Leakage Detection System
Raspberry Pi + MQ-series gas sensors + MCP3008 ADC (SPI).

Reads analog gas levels from several MQ sensors through an MCP3008, calibrates a
clean-air baseline for each channel at start-up, and raises a buzzer/LED alarm when a
channel stays above its threshold. Confirmation samples and hysteresis reduce
false alarms.

Run on the Pi:        python3 gas_monitor.py
Run without hardware: python3 gas_monitor.py --simulate
"""
import argparse
import logging
import random
import time

# ---------------- Configuration (edit to match your wiring) ----------------
SENSORS = [
    # name, MCP3008 channel, alarm margin above clean-air baseline (ADC counts, 0-1023)
    {"name": "MQ-2 (LPG/smoke)",     "channel": 0, "margin": 150},
    {"name": "MQ-7 (CO)",            "channel": 1, "margin": 120},
    {"name": "MQ-135 (air quality)", "channel": 2, "margin": 100},
]
BUZZER_PIN = 18          # BCM numbering
LED_PIN = 23             # BCM numbering
VREF = 3.3               # MCP3008 reference voltage
CONFIRM_SAMPLES = 3      # consecutive samples needed to raise or clear an alarm
HYSTERESIS = 20          # counts below threshold before an alarm can clear
# ---------------------------------------------------------------------------


class MCP3008:
    """10-bit SPI ADC. Returns raw counts 0-1023."""

    def __init__(self, bus=0, device=0):
        import spidev
        self.spi = spidev.SpiDev()
        self.spi.open(bus, device)
        self.spi.max_speed_hz = 1_350_000

    def read(self, channel):
        reply = self.spi.xfer2([1, (8 + channel) << 4, 0])
        return ((reply[1] & 3) << 8) | reply[2]

    def advance(self):
        pass


class SimulatedADC:
    """Fake ADC for testing without hardware: clean air, one noise spike, one real leak."""

    BASE = {0: 210, 1: 180, 2: 240}

    def __init__(self, seed=1):
        self.rng = random.Random(seed)
        self.step = 0

    def advance(self):
        self.step += 1

    def read(self, channel):
        value = self.BASE.get(channel, 200) + self.rng.gauss(0, 6)
        if channel == 1 and self.step == 45:            # single-sample noise spike
            value += 300
        if channel == 0 and 70 <= self.step <= 110:     # genuine leak on channel 0
            value += min(400, (self.step - 69) * 25)
        return max(0, min(1023, int(value)))


class GpioAlarm:
    """Buzzer and LED on Raspberry Pi GPIO."""

    def __init__(self, buzzer_pin, led_pin):
        import RPi.GPIO as GPIO
        self.GPIO = GPIO
        self.pins = (buzzer_pin, led_pin)
        GPIO.setmode(GPIO.BCM)
        GPIO.setup(self.pins, GPIO.OUT, initial=GPIO.LOW)

    def set(self, on):
        self.GPIO.output(self.pins, self.GPIO.HIGH if on else self.GPIO.LOW)

    def close(self):
        self.GPIO.cleanup()


class ConsoleAlarm:
    """Stand-in alarm for simulation mode."""

    def set(self, on):
        pass

    def close(self):
        pass


class SensorState:
    def __init__(self, cfg):
        self.name = cfg["name"]
        self.channel = cfg["channel"]
        self.margin = cfg["margin"]
        self.baseline = 0.0
        self.over = 0
        self.under = 0
        self.alarmed = False

    @property
    def threshold(self):
        return self.baseline + self.margin

    def update(self, raw):
        """Return 'ALARM', 'CLEARED' or None when the alarm state changes."""
        if raw > self.threshold:
            self.over += 1
            self.under = 0
        elif raw < self.threshold - HYSTERESIS:
            self.under += 1
            self.over = 0
        if not self.alarmed and self.over >= CONFIRM_SAMPLES:
            self.alarmed = True
            return "ALARM"
        if self.alarmed and self.under >= CONFIRM_SAMPLES:
            self.alarmed = False
            return "CLEARED"
        return None


def calibrate(adc, states, samples, interval):
    """Average clean-air readings to set each channel's baseline."""
    totals = {s.channel: 0 for s in states}
    for _ in range(samples):
        for s in states:
            totals[s.channel] += adc.read(s.channel)
        adc.advance()
        time.sleep(interval)
    for s in states:
        s.baseline = totals[s.channel] / samples
        logging.info("Calibrated %-22s baseline=%6.1f  threshold=%6.1f",
                     s.name, s.baseline, s.threshold)


def main():
    parser = argparse.ArgumentParser(description="Gas leakage detection monitor")
    parser.add_argument("--simulate", action="store_true", help="use a fake ADC, no hardware")
    parser.add_argument("--interval", type=float, default=0.5, help="seconds between samples")
    parser.add_argument("--samples", type=int, default=0, help="stop after N samples (0 = run
