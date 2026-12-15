import unittest
from unittest.mock import call, patch

import serial

from ArduinoControl import ArduinoControl


class ArduinoControlTests(unittest.TestCase):
    @patch("ArduinoControl.serial.Serial")
    def test_start_stop_and_close(self, serial_port):
        motor = ArduinoControl()
        motor.connect()
        motor.start()
        motor.stop()
        motor.close()

        serial_port.assert_called_once_with("COM7", 9600, timeout=1, write_timeout=1)
        self.assertEqual(serial_port.return_value.write.call_args_list,
                         [call(b"M"), call(b"S"), call(b"S")])
        serial_port.return_value.close.assert_called_once()

    @patch("ArduinoControl.serial.Serial")
    def test_close_releases_port_when_stop_fails(self, serial_port):
        motor = ArduinoControl()
        motor.connect()
        serial_port.return_value.write.side_effect = serial.SerialException("write failed")

        with self.assertRaises(serial.SerialException):
            motor.close()

        serial_port.return_value.close.assert_called_once()
        self.assertIsNone(motor.arduino)


if __name__ == "__main__":
    unittest.main()
