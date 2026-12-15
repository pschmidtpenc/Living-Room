# M5StickCPlus Motor Controller

This project implements a vibration motor controller using an M5StickCPlus device. It can be controlled via both Serial and UDP (WiFi) communication, making it versatile for various applications requiring vibration feedback.

## Hardware Requirements

- M5StickCPlus device
- Grove Vibration motor (connected to GPIO pin)

## Features

- Dual communication modes: Serial and/or WiFi (UDP)
- Configurable motor frequency and intensity
- Frequency compensation for consistent vibration feel
- Status display showing operation mode and connection details
- Screen toggle capability for power saving

## Required Libraries

To use this project, you'll need to install the following libraries in your PlatformIO environment:

- **M5StickCPlus**: For controlling the M5StickCPlus device
- **ArduinoThread**: For multi-threaded operation on the ESP32
- **WiFi**: Comes with ESP32 Arduino core, for WiFi connectivity
- **WiFiUdp**: Comes with ESP32 Arduino core, for UDP communications

You can install these through the PlatformIO Library Manager or by adding them to your `platformio.ini` file.

## Setup Instructions

1. Clone this repository
2. Open the project in PlatformIO
3. Modify the WiFi credentials and other configuration parameters in main.cpp if needed
4. Build and upload to your M5StickCPlus

## WiFi Configuration

**Important:** WiFi credentials are hardcoded in the main.cpp file. Before using the device, you should update these constants:

```cpp
const char* WIFI_SSID = "Wifi name";      // Change to your WiFi network name
const char* WIFI_PASSWORD = "Wifi Password";     // Change to your WiFi password
```

Once the device connects to WiFi, the current IP address and UDP port will be displayed on the screen in the status area at the top. You'll need this information to send UDP commands to the device.

## Configuration Options

You can customize the behavior by modifying these constants in main.cpp:

```cpp
// Communication configuration
const bool ENABLE_SERIAL = true;    // Enable/disable serial communication
const bool ENABLE_WIFI = true;      // Enable/disable WiFi
const int UDP_PORT = 5555;         // UDP listening port
const int SERIAL_BAUD_RATE = 9600;

// Motor defaults
const int DEFAULT_FREQUENCY = 1;     // Default motor frequency in Hz
const int DEFAULT_INTENSITY = 500;   // Default intensity (0-5000)
const int DEFAULT_RESOLUTION = 10;   // PWM resolution bits
const int DEFAULT_LED_CHANNEL = 0;   // ESP32 PWM channel
const float DEFAULT_COMPENSATION_EXPONENT = 0.4;  // Frequency compensation
```

### Toggling Communication Methods

The code allows you to enable or disable Serial and/or WiFi communication by changing these constants:

```cpp
const bool ENABLE_SERIAL = true;  // Set to false to disable Serial
const bool ENABLE_WIFI = true;    // Set to false to disable WiFi
```

If you disable WiFi, the device will operate in Serial-only mode. If you disable Serial, the device will operate in WiFi-only mode. If you enable both, the device supports both communication channels simultaneously.

## Communication Protocol

The motor controller accepts commands in a simple format through both Serial and UDP interfaces:

### Command Format

- Set frequency: `f=100` (sets frequency to 100 Hz)
- Set intensity: `i=200` (sets intensity to 200, range 0-5000)
- Set resolution: `r=10` (sets PWM resolution to 10 bits)
- Toggle screen: `s=0` (turn screen off - requires device restart to turn back on)
- Custom compensation: `c=1.2` (set frequency compensation exponent)

### Serial Communication

Connect to the device using any serial terminal at the configured baud rate (default 9600) and send commands in the format above.

### UDP Communication

Send UDP packets to the device's IP address (shown on the display) on the configured port (default 5555) with commands in the same format.

## Testing Tools

The project includes two Python scripts for testing the controller over UDP:

### packet_sender_noise.py

This script sends random frequency values to test the motor's response to unpredictable inputs:

```bash
python packet_sender_noise.py --ip 192.168.1.100 --port 5555 --max_freq 500 --cycles 4 --rate 0.25
```

Options:
- `--ip`: Target device IP address (as shown on the M5StickCPlus display)
- `--port`: UDP port (default 5555)
- `--max_freq`: Maximum frequency value (default 10)
- `--cycles`: Number of test cycles (0 for infinite)
- `--rate`: Time between samples in seconds (default 0.25)
- `--duration`: Duration of one cycle in seconds (default 2.0)

The script generates random frequency values between 0 and `max_freq` and sends them as formatted UDP commands. It provides progress feedback and attempts to receive acknowledgments from the device.

### packet_sender_sine.py

This script sends sinusoidal frequency patterns for smooth testing, making the motor frequency gradually increase and decrease:

```bash
python packet_sender_sine.py --ip 192.168.1.100 --port 5555 --max_freq 500 --cycles 4
```

Options:
- Same options as packet_sender_noise.py, but the default rate is much faster (0.00005 seconds)

The script generates a sinusoidal wave pattern where the frequency follows a smooth curve from 0 up to `max_freq` and back down. This creates a gradual ramping effect that's useful for testing how the motor responds to changing frequencies.

## Operation Modes

The device operates in one of several modes, displayed on the status bar:
- **WiFi + Serial**: Both communication methods enabled and WiFi is connected
- **WiFi Only**: Only UDP communication active (WiFi connected)
- **Serial Only**: Only serial communication active (WiFi disabled or not connected)
- **Standalone**: No external communication enabled

## Device Interface

- The screen shows current status including connection details in the top section
- Commands and frequency/intensity settings are shown in the bottom section
- The device supports frequency compensation to maintain consistent vibration feel across frequencies
- The display can be toggled off to save power (requires device restart to turn back on)

## How It Works

The code uses a "multi-threaded" approach with three main "threads":

1. **Serial Thread**: Handles incoming serial commands
2. **UDP Thread**: Listens for UDP packets and processes commands
3. **Motor Thread**: Updates motor PWM based on current settings

The frequency compensation feature adjusts the motor power based on the current frequency to provide consistent vibration intensity. This helps maintain a perceptually constant feeling as frequency changes.

## Power Management

The device supports turning off the screen to save power using the `s=0` command. Note that once the screen is turned off, the device must be restarted to turn it back on.