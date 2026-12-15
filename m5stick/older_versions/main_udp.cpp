#include <Arduino.h>
#include <M5StickCPlus.h>
#include <WiFi.h>
#include <WiFiUdp.h>

// WiFi credentials
const char* ssid = "YOUR_WIFI_SSID";
const char* password = "YOUR_WIFI_PASSWORD";

// UDP settings
WiFiUDP udp;  // Changed from WiFiUdp to WiFiUDP (uppercase)
const int udpPort = 5555;
char packetBuffer[256]; // Buffer to hold incoming packets


void setup() {
  // put your setup code here, to run once:
  M5.begin();
  M5.Lcd.setTextColor(RED);
  M5.Lcd.setTextSize(2); // Smaller text to fit more on screen
  M5.Lcd.setRotation(3);
  M5.Lcd.println("UDP Listener");
  
  // Connect to WiFi
  M5.Lcd.println("Connecting...");
  WiFi.begin(ssid, password);
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    M5.Lcd.print(".");
  }
  
  // Display IP address
  M5.Lcd.println();
  M5.Lcd.print("IP: ");
  M5.Lcd.println(WiFi.localIP());
  
  // Begin UDP listening
  udp.begin(udpPort);
  M5.Lcd.print("Port: ");
  M5.Lcd.println(udpPort);
}

void loop() {
  // put your main code here, to run repeatedly:
  // Check if data is available
  int packetSize = udp.parsePacket();
  if (packetSize) {
    // Clear screen for new message
    M5.Lcd.fillScreen(BLACK);
    M5.Lcd.setCursor(0, 0);
    
    // Display sender info
    M5.Lcd.print("From: ");
    M5.Lcd.print(udp.remoteIP());
    M5.Lcd.print(":");
    M5.Lcd.println(udp.remotePort());
    
    // Read the packet into the buffer
    int len = udp.read(packetBuffer, 255);
    if (len > 0) {
      packetBuffer[len] = 0; // Null-terminate the string
    }
    
    // Display received data
    M5.Lcd.println("Data:");
    M5.Lcd.println(packetBuffer);
    
    delay(1000); // Pause briefly before accepting next packet    
  }
}
