# Gas Leakage Detection System

An IoT safety system on a **Raspberry Pi** that samples analog gas levels from **MQ-series sensors** through an **MCP3008 ADC over SPI**, and triggers a buzzer and LED alarm when a gas level rises above a calibrated threshold.

## Overview
MQ sensors give an analog voltage, and the Raspberry Pi has no analog inputs. The MCP3008 converts each sensor's output to a 10-bit digital value that the Pi reads over SPI. The program calibrates a clean-air baseline for every channel at start-up, then compares live readings against a per-channel threshold.

## Features
- Reads multiple gas sensors through an MCP3008 (SPI, 8 channels available)
- Start-up calibration: each channel gets its own baseline and threshold
- False-alarm reduction: an alarm needs several consecutive high samples, and clears only after readings drop below the threshold by a hysteresis margin
- Multi-channel alarm output: buzzer and LED, plus a timestamped log file (`gas_log.txt`)
- Simulation mode (`--simulate`) to test the logic without any hardware

## Hardware
| Part | Purpose |
|---|---|
| Raspberry Pi | Controller |
| MQ-series sensor modules (MQ-2, MQ-7, MQ-135) | Gas sensing, one per channel |
| MCP3008 | 10-bit SPI analog-to-digital converter |
| Buzzer and LED (with resistor) | Alarm output |

### Wiring (BCM GPIO numbers)
| MCP3008 pin | Raspberry Pi |
|---|---|
| VDD, VREF | 3.3 V |
| AGND, DGND | GND |
| CLK | GPIO 11 (SCLK) |
| DOUT | GPIO 9 (MISO) |
| DIN | GPIO 10 (MOSI) |
| CS/SHDN | GPIO 8 (CE0) |
| CH0, CH1, CH2 | MQ sensor analog outputs |

Buzzer on GPIO 18 and LED on GPIO 23 (change these in `gas_monitor.py`).

> MQ modules are usually powered at 5 V, so their analog output can exceed 3.3 V. Scale it down with a voltage divider before connecting it to the MCP3008.

## How It Works
1. **Warm-up:** the sensors heat up for 60 seconds in clean air.
2. **Calibration:** 20 readings per channel are averaged to set the baseline. Threshold = baseline + a per-sensor margin.
3. **Monitoring:** each channel is read every 0.5 s. An alarm is raised after 3 consecutive samples above the threshold, and cleared after 3 samples below `threshold - 20`.
4. **Output:** the buzzer and LED turn on while any channel is in alarm, and every state change is logged with a timestamp.

## Setup
Enable SPI on the Pi (`sudo raspi-config` → Interface Options → SPI), then:
```bash
pip install -r requirements.txt
python3 gas_monitor.py
```

Test without hardware:
```bash
python3 gas_monitor.py --simulate --interval 0.01 --samples 130
```

## Project Structure
```
├── gas_monitor.py
├── requirements.txt
├── images/
│   └── circuit.jpg
└── README.md
```

## Skills Demonstrated
SPI peripheral interfacing, ADC sampling, sensor calibration, threshold and hysteresis design, GPIO control on Raspberry Pi, Python embedded programming.

## Author
Ram Naresh Sameera Reddy T R • [GitHub](https://github.com/RamNaresh-ai) • ramnareshsameerareddytr@gmail.com
