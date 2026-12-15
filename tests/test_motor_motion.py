import ast
from pathlib import Path
import struct
import types
import unittest
from unittest.mock import Mock, call

import numpy as np
import serial


# Load App without running the module's socket and Tk startup code.
source = Path(__file__).resolve().parents[1] / "Sensorimotor_loop.py"
tree = ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
app_node = next(node for node in tree.body
                if isinstance(node, ast.ClassDef) and node.name == "App")
app_node.body = [node for node in app_node.body if isinstance(node, ast.FunctionDef)
                 and node.name in ("toggle_motor", "start_motor", "stop_motor_for_motion",
                                   "trigger_motor_for_motion", "send")]
namespace = {
    "np": np, "struct": struct, "serial": serial,
    "tk": types.SimpleNamespace(NORMAL="normal", DISABLED="disabled"),
    "messagebox": Mock(), "time": Mock(),
}
exec(compile(ast.Module(body=[app_node], type_ignores=[]), str(source), "exec"), namespace)
App = namespace["App"]


class MotorMotionTests(unittest.TestCase):
    def setUp(self):
        self.app = App.__new__(App)
        self.app.motor = Mock()
        self.app.motor.arduino = Mock()
        self.app.motor_running = False
        self.app.motor_start_after = None
        self.app.last_motor_trigger = float("-inf")
        self.app.playing = False
        self.app.stop_playback = False
        self.app.was_handstanding = False
        self.app.handstand_block_until = float("-inf")
        self.app.HANDSTAND_BLOCK_S = 15
        self.app.motor_button = Mock()
        self.app.root = Mock()
        namespace["messagebox"].reset_mock()
        namespace["time"].monotonic.return_value = 10

    def test_automatic_trigger_cooldown_starts_after_motor_start(self):
        self.app.motor.arduino = None
        self.app.root.after.return_value = "pending"
        self.app.trigger_motor_for_motion()
        namespace["time"].monotonic.return_value = 12
        self.app.start_motor()
        namespace["time"].monotonic.return_value = 13.99
        self.app.trigger_motor_for_motion()
        self.app.motor.stop.assert_not_called()
        namespace["time"].monotonic.return_value = 14
        self.app.trigger_motor_for_motion()
        self.app.motor.stop.assert_called_once()

    def test_safety_stop_bypasses_cooldown_and_does_not_restart(self):
        self.app.motor_running = True
        self.app.last_motor_trigger = 10
        self.app.stop_motor_for_motion()
        self.app.stop_motor_for_motion()
        self.app.motor.stop.assert_called_once()
        self.assertFalse(self.app.motor_running)
        self.app.trigger_motor_for_motion()
        self.app.motor.start.assert_not_called()

    def test_safety_stop_cancels_pending_start(self):
        self.app.motor_start_after = "pending"
        self.app.stop_motor_for_motion()
        self.app.root.after_cancel.assert_called_once_with("pending")
        self.assertIsNone(self.app.motor_start_after)
        self.app.trigger_motor_for_motion()
        self.app.motor.start.assert_not_called()

    def test_failed_stop_keeps_running_state(self):
        self.app.motor_running = True
        self.app.motor.stop.side_effect = serial.SerialException("disconnected")
        self.app.stop_motor_for_motion()
        self.assertTrue(self.app.motor_running)
        namespace["messagebox"].showerror.assert_called_once()

    def test_send_stops_on_high_intermediate_average_without_handstand(self):
        app = self.app
        app.motor_running = True
        app.Intensity_txt = Mock()
        app.Intensity_txt.get.return_value = "100"
        app.Frequency_txt = Mock()
        app.Frequency_txt.get.return_value = "5"
        app.selected_window = Mock()
        app.selected_window.get.return_value = "Manual"
        app.selected_sensor = Mock()
        app.selected_sensor.get.return_value = "LeftArm"
        app.is_updating = True
        app.buffer_size = 45
        app.data_buffer = np.zeros((45, 10))
        app.window = np.zeros((30, 10))
        app.current_index = 0
        app.data_count = 29
        app.step = 14
        app.step_size = 15
        app.window_start = 0
        app.avg_history = []
        receiver = Mock()
        receiver.recvfrom.return_value = (struct.pack("803f", *([0] * 803)), None)
        moving_avg = Mock()
        moving_avg.update.side_effect = [5.1] + [0.1] * 29
        namespace.update({
            "number_of_feature": 10, "window_size": 30,
            "select": types.SimpleNamespace(select=Mock(return_value=([receiver], [], []))),
            "recvd_sock": receiver, "compute_sensordata_mat": Mock(return_value=np.zeros((30, 6))),
            "moving_avg": moving_avg, "process_signal_v1": Mock(return_value=0),
            "filter_b": None, "filter_a": None,
            "get_rotation_matrix_1": Mock(return_value=np.zeros((3, 3))),
        })

        app.send()

        app.motor.stop.assert_called_once()
        self.assertFalse(app.motor_running)
        app.root.after.assert_has_calls([call(1, app.send)])

        app.motor.stop.reset_mock()
        app.motor_running = True
        app.data_count = 29
        app.step = 14
        moving_avg.update.side_effect = [5.0] + [0.1] * 29
        app.send()
        app.motor.stop.assert_not_called()

        app.data_count = 29
        app.step = 14
        app.threshold_values = [Mock()]
        app.threshold_values[0].get.return_value = 0.05
        moving_avg.update.side_effect = [5.1] + [0.1] * 29
        rotation = np.zeros((3, 3))
        rotation[1, 0] = 1
        namespace["get_rotation_matrix_1"].return_value = rotation
        namespace.update({"sock": Mock(), "UDP_IP": "127.0.0.1", "UDP_PORT": 5555})
        app.send()
        app.motor.stop.assert_called_once()
        app.motor.start.assert_not_called()


if __name__ == "__main__":
    unittest.main()
