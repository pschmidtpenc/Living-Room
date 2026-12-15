#include <M5StickCPlus.h>
#include <Thread.h>
#include <WiFi.h>
#include <WiFiUdp.h>

// Communication mode configuration (enable/disable modules)
const bool ENABLE_SERIAL = true;
const bool ENABLE_WIFI = true;

// Pin definitions
#define MOTOR_PIN 33

// Safety and configuration constraints
const int MIN_INTENSITY = 0;
const int MAX_INTENSITY = 5000;
const int DEFAULT_INTENSITY = 500;

const int MIN_FREQUENCY = 0;
const int MAX_FREQUENCY = 1000;
const int DEFAULT_FREQUENCY = 9;

const int MIN_RESOLUTION = 1;
const int MAX_RESOLUTION = 16;
const int DEFAULT_RESOLUTION = 10;

const int DEFAULT_LED_CHANNEL = 0;

const int SERIAL_BAUD_RATE = 9600;
const int SERIAL_BUFFER_SIZE = 50;
const int SERIAL_CHECK_INTERVAL_MS = 200;
const int MOTOR_CONTROL_INTERVAL_MS = 20; // Run motor controller at 50Hz for smooth control

const int REFERENCE_FREQUENCY = 1000;
const float DEFAULT_COMPENSATION_EXPONENT = 0.4;
const float MIN_COMPENSATION_EXPONENT = 0.0;
const float MAX_COMPENSATION_EXPONENT = 2.0;
const float MIN_COMPENSATION_FACTOR = 0.0001;
const float MAX_COMPENSATION_FACTOR = 1000.0;

// Screen control constants
const int SCREEN_OFF = 0;

// WiFi and UDP configuration
const char* WIFI_SSID = "YOUR_WIFI_SSID";
const char* WIFI_PASSWORD = "YOUR_WIFI_PASSWORD";
const int UDP_PORT = 5555;
const int UDP_CHECK_INTERVAL_MS = 10;
const int UDP_BUFFER_SIZE = 256;

// Display configuration
const int STATUS_AREA_HEIGHT = 45;  // Increased height for status information
const int COMMAND_AREA_Y = STATUS_AREA_HEIGHT + 5;  // Added more space between areas

// Global variables for display state
String statusIP = "Not connected";
String statusPort = "N/A";
boolean lastConnectionState = false;
boolean screenEnabled = true;  // Track whether the screen is on or off

struct MotorConfig {
    int freq = DEFAULT_FREQUENCY;
    int ledChannel = DEFAULT_LED_CHANNEL;
    int resolution = DEFAULT_RESOLUTION;
    int userIntensity = DEFAULT_INTENSITY;
    int actualIntensity = DEFAULT_INTENSITY;
    float compensationExponent = DEFAULT_COMPENSATION_EXPONENT;
};

struct SerialComm {
    String inputString = "";
    boolean stringComplete = false;
};

struct UdpComm {
    char packetBuffer[UDP_BUFFER_SIZE];
    boolean isConnected = false;
};

MotorConfig motorConfig;
SerialComm serialComm;
UdpComm udpComm;
WiFiUDP udp;
Thread serialThread = Thread();
Thread motorThread = Thread();
Thread udpThread = Thread();

void setupMotor();
void setupDisplay();
void setupWifi();
void serialHandler();
void motorHandler();
void udpHandler();
void processCommand(String command);
void updateMotor();
int calculateCompensatedIntensity(int intensity, int frequency, int resolution);
void updateStatusBar();
void toggleScreen(boolean enabled);

void setup()
{
    M5.begin();
    
    // Setup display first
    setupDisplay();
    
    // Setup motor
    setupMotor();
    
    // Initialize threads and communications based on configuration
    if (ENABLE_SERIAL) {
        Serial.begin(SERIAL_BAUD_RATE);
        serialComm.inputString.reserve(SERIAL_BUFFER_SIZE);
        serialThread.onRun(serialHandler);
        serialThread.setInterval(SERIAL_CHECK_INTERVAL_MS);
    }
    
    // Motor thread always runs
    motorThread.onRun(motorHandler);
    motorThread.setInterval(MOTOR_CONTROL_INTERVAL_MS);
    
    // Setup WiFi if enabled (only at startup)
    if (ENABLE_WIFI) {
        setupWifi();
        
        // Only set up UDP thread if WiFi is successfully connected
        if (udpComm.isConnected) {
            udpThread.onRun(udpHandler);
            udpThread.setInterval(UDP_CHECK_INTERVAL_MS);
        }
    }
    
    // Update status bar with final configuration
    updateStatusBar();
}

void updateStatusBar() {
    // Save current cursor position
    int currentY = M5.Lcd.getCursorY();
    int currentX = M5.Lcd.getCursorX();
    
    // Draw status area with black background
    M5.Lcd.fillRect(0, 0, M5.Lcd.width(), STATUS_AREA_HEIGHT, BLACK);
    M5.Lcd.setCursor(0, 0);
    
    // Show operating mode
    M5.Lcd.setTextColor(WHITE);
    if (ENABLE_SERIAL && ENABLE_WIFI && udpComm.isConnected) {
        M5.Lcd.println("MODE: WIFI+SERIAL");
    } else if (ENABLE_WIFI && udpComm.isConnected) {
        M5.Lcd.println("MODE: WIFI ONLY");
    } else if (ENABLE_SERIAL) {
        M5.Lcd.println("MODE: SERIAL ONLY");
    } else {
        M5.Lcd.println("MODE: STANDALONE");
    }
    
    // Show IP address if WiFi is enabled
    if (ENABLE_WIFI) {
        M5.Lcd.setTextColor(YELLOW);
        M5.Lcd.print("IP: ");
        M5.Lcd.println(statusIP);
    
        // Show UDP port
        M5.Lcd.print("UDP: ");
        M5.Lcd.println(statusPort);
    }
    
    // Restore text color and cursor position
    M5.Lcd.setTextColor(RED);
    M5.Lcd.setCursor(currentX, currentY);
}

void setupDisplay() {
    M5.Lcd.setTextColor(RED);
    M5.Lcd.setTextSize(2);
    M5.Lcd.setRotation(3);
    M5.Lcd.fillScreen(BLACK);
    M5.Lcd.setCursor(0, COMMAND_AREA_Y);
    M5.Lcd.println("Motor Controller");
}

void setupMotor() {
    ledcSetup(motorConfig.ledChannel, motorConfig.freq, motorConfig.resolution);
    ledcAttachPin(MOTOR_PIN, motorConfig.ledChannel);
}

void setupWifi() {
    if (!ENABLE_WIFI) {
        udpComm.isConnected = false;
        statusIP = "WiFi Disabled";
        statusPort = "N/A";
        return;
    }

    // Display connection message at top of screen
    M5.Lcd.fillScreen(BLACK);
    M5.Lcd.setCursor(0, 0);
    M5.Lcd.print("Connecting WiFi");
    
    int attempts = 0;
    bool dotVisible = false;
    int dotX = M5.Lcd.getCursorX(); // Position dot after text
    int dotY = M5.Lcd.getCursorY();
    
    while (WiFi.status() != WL_CONNECTED && attempts < 20) {
        
        // Try to connect to WiFi
        WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
    
        // Toggle the dot visibility
        if (dotVisible) {
            M5.Lcd.fillRect(dotX, dotY, 10, 16, BLACK); // Erase the dot
            dotVisible = false;
        } else {
            M5.Lcd.setCursor(dotX, dotY);
            M5.Lcd.print(".");
            dotVisible = true;
        }
        
        delay(500);
        attempts++;
    }
    
    // Clear the screen
    M5.Lcd.fillScreen(BLACK);
    
    if (WiFi.status() == WL_CONNECTED) {
        // Begin UDP here so we're sure it's ready when WiFi connects
        udp.begin(UDP_PORT);
        
        statusIP = WiFi.localIP().toString();
        statusPort = String(UDP_PORT);
        udpComm.isConnected = true;
        lastConnectionState = true;
        
    } else {
        statusIP = "Not connected";
        statusPort = "N/A";
        udpComm.isConnected = false;
        lastConnectionState = false;
        
        //M5.Lcd.setCursor(0, COMMAND_AREA_Y);
        //M5.Lcd.println("WiFi connection failed!");
    }
    
    // Update status bar
    updateStatusBar();
    delay(1000); // Allow time to read the connection status
}

void serialHandler() {
    if (!ENABLE_SERIAL) return;
    
    while (Serial.available()) {
        char inChar = (char)Serial.read();
        if (inChar == '\n' || inChar == '\r') {
            if (serialComm.inputString.length() > 0) {
                serialComm.stringComplete = true;
            }
        } else {
            serialComm.inputString += inChar;
        }
    }
    
    if (serialComm.stringComplete) {
        processCommand(serialComm.inputString);
        serialComm.inputString = "";
        serialComm.stringComplete = false;
    }
}

void motorHandler() {
    updateMotor();
}

void udpHandler() {
    if (!ENABLE_WIFI || !udpComm.isConnected) return;
    
    bool packetReceived = false;
    String latestCommand = "";
    
    // Keep reading packets until the buffer is empty
    // This discards old packets and keeps only the last one
    while (true) {
        int packetSize = udp.parsePacket();
        if (!packetSize) break;  // No more packets available
        
        // Read this packet
        int len = udp.read(udpComm.packetBuffer, UDP_BUFFER_SIZE - 1);
        if (len > 0) {
            udpComm.packetBuffer[len] = 0;
            latestCommand = String(udpComm.packetBuffer);
            packetReceived = true;
        }
    }
    
    // Process only the last received packet
    if (packetReceived) {
        processCommand(latestCommand);
        
        // Send acknowledgment for the last command
        udp.beginPacket(udp.remoteIP(), udp.remotePort());
        udp.print("ACK: " + latestCommand);
        udp.endPacket();
    }
}

int calculateCompensatedIntensity(int intensity, int frequency, int resolution) {
    int maxValue = (1 << resolution) - 1;
    float compensationFactor = pow((float)frequency / REFERENCE_FREQUENCY, motorConfig.compensationExponent);
    compensationFactor = constrain(compensationFactor, MIN_COMPENSATION_FACTOR, MAX_COMPENSATION_FACTOR);
    int compensatedValue = (int)(intensity * compensationFactor);
    return constrain(compensatedValue, 0, maxValue);
}

void updateMotor() {
    motorConfig.actualIntensity = calculateCompensatedIntensity(
        motorConfig.userIntensity, 
        motorConfig.freq, 
        motorConfig.resolution
    );
    ledcWrite(motorConfig.ledChannel, motorConfig.actualIntensity);
}

void toggleScreen(boolean enabled) {
    // Modified to only support turning the screen off
    if (!enabled) {
        screenEnabled = false;
        M5.Axp.ScreenBreath(0);       // Turn screen brightness to minimum
        
        // Additional power-saving measures:
        M5.Axp.SetLDO2(false);        // Turn off the screen power completely
        //M5.Axp.SetLDO3(false);        // Turn off peripheral power if not needed
        
        // Optional: Set CPU to lower frequency to save more power
        // setCpuFrequencyMhz(80);     // Reduce from 240MHz to 80MHz
    }
    // Screen on functionality removed - will require reset
}

void processCommand(String command) {
    // Only update display if screen is on
    if (screenEnabled) {
        // Clear only the command area, not the status area
        M5.Lcd.fillRect(0, COMMAND_AREA_Y, M5.Lcd.width(), 
                        M5.Lcd.height() - COMMAND_AREA_Y, BLACK);
        M5.Lcd.setCursor(0, COMMAND_AREA_Y);
        M5.Lcd.println("Cmd: " + command);
        
        // Check if connection state has changed
        if (udpComm.isConnected != lastConnectionState) {
            lastConnectionState = udpComm.isConnected;
            updateStatusBar();
        }
    }
    
    int equalsPos = command.indexOf('=');
    if (equalsPos != -1) {
        String param = command.substring(0, equalsPos);
        String valueStr = command.substring(equalsPos + 1);
        
        if (param == "i") {
            int value = valueStr.toInt();
            motorConfig.userIntensity = constrain(value, MIN_INTENSITY, MAX_INTENSITY);
            if (screenEnabled) {
                M5.Lcd.println("Set intensity: " + String(motorConfig.userIntensity));
            }
            Serial.println("Set intensity to " + String(motorConfig.userIntensity));
        } 
        else if (param == "f") {
            int value = valueStr.toInt();
            motorConfig.freq = constrain(value, MIN_FREQUENCY, MAX_FREQUENCY);
            ledcSetup(motorConfig.ledChannel, motorConfig.freq, motorConfig.resolution);
            if (screenEnabled) {
                M5.Lcd.println("Set freq: " + String(motorConfig.freq));
            }
            Serial.println("Set frequency to " + String(motorConfig.freq));
        } 
        else if (param == "r") {
            int value = valueStr.toInt();
            motorConfig.resolution = constrain(value, MIN_RESOLUTION, MAX_RESOLUTION);
            ledcSetup(motorConfig.ledChannel, motorConfig.freq, motorConfig.resolution);
            if (screenEnabled) {
                M5.Lcd.println("Set resolution: " + String(motorConfig.resolution));
            }
            Serial.println("Set resolution to " + String(motorConfig.resolution));
        }
        else if (param == "c") {
            float value = valueStr.toFloat();
            motorConfig.compensationExponent = constrain(value, MIN_COMPENSATION_EXPONENT, MAX_COMPENSATION_EXPONENT);
            if (screenEnabled) {
                M5.Lcd.println("Set compensation: " + String(motorConfig.compensationExponent));
            }
            Serial.println("Set compensation exponent to " + String(motorConfig.compensationExponent));
        }
        else if (param == "s") {
            int value = valueStr.toInt();
            if (value == SCREEN_OFF) {
                toggleScreen(false); // Only allow turning the screen off
                Serial.println("Screen turned OFF");
            } else {
                if (screenEnabled) {
                    M5.Lcd.println("Restart the device to turn on the screen");
                }
                Serial.println("Restart the device to turn on the screen");
            }
        }
        else {
            if (screenEnabled) {
                M5.Lcd.println("Unknown param");
            }
            Serial.println("Unknown parameter");
        }
    } else {
        if (screenEnabled) {
            M5.Lcd.println("Invalid format");
        }
        Serial.println("Use format: parameter=value");
        
        if (udpComm.isConnected) {
            udp.beginPacket(udp.remoteIP(), udp.remotePort());
            udp.print("Error: Use format parameter=value");
            udp.endPacket();
        }
    }
}

void loop()
{
    // Run UDP thread if WiFi is enabled and connected
    if (ENABLE_WIFI && udpComm.isConnected && udpThread.shouldRun()) {
        udpThread.run();
    }
    
    // Run serial thread if enabled
    if (ENABLE_SERIAL && serialThread.shouldRun()) {
        serialThread.run();
    }
    
    // Always run the motor thread
    if (motorThread.shouldRun()) {
        motorThread.run();
    }
    
    M5.update();
}