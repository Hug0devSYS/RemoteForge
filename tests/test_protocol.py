import unittest
from relay.server import valid_session_code, validate_control_message
from host.windows_input import virtual_key

class ProtocolTests(unittest.TestCase):
    def test_session_code(self):
        self.assertTrue(valid_session_code("123456"))
        self.assertFalse(valid_session_code("12345"))
        self.assertFalse(valid_session_code("12A456"))

    def test_mouse_coordinates_are_restricted(self):
        self.assertEqual(validate_control_message({"type":"mouse_move","x":0.5,"y":1}), {"type":"mouse_move","x":0.5,"y":1.0})
        self.assertIsNone(validate_control_message({"type":"mouse_move","x":2,"y":0}))

    def test_unknown_messages_are_rejected(self):
        self.assertIsNone(validate_control_message({"type":"shell","command":"whoami"}))
        self.assertIsNone(validate_control_message({"type":"file_upload"}))

    def test_keyboard_mapping(self):
        self.assertEqual(virtual_key("KeyA"), 65)
        self.assertEqual(virtual_key("Enter"), 13)
        self.assertIsNone(virtual_key("UnknownKey"))

if __name__ == "__main__":
    unittest.main()
