import time
import serial


class ArduinoControl:
    def __init__(self, port="COM7"):
        self.port = port
        self.arduino = None

    def connect(self):
        self.arduino = serial.Serial(self.port, 9600, timeout=1, write_timeout=1)

    def start(self):
        self.arduino.write(b"M")

    def stop(self):
        self.arduino.write(b"S")

    def close(self):
        if self.arduino is not None:
            try:
                self.stop()
            finally:
                self.arduino.close()
                self.arduino = None


if __name__ == "__main__":
    with serial.Serial("COM7", 9600, timeout=1) as arduino:
        time.sleep(2)  # L'Arduino peut redémarrer à l'ouverture du port

        try:
            arduino.write(b"M")
            print(arduino.readline().decode().strip())

            time.sleep(3)  # Le moteur tourne pendant 3 secondes
        finally:
            arduino.write(b"S")
            print(arduino.readline().decode().strip())

