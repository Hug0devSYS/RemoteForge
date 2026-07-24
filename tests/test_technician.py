import unittest
from types import SimpleNamespace
from client.keymap import browser_key_code


class TechnicianKeyTests(unittest.TestCase):
    def test_letter_mapping(self):
        self.assertEqual(browser_key_code(SimpleNamespace(keysym="a")), "KeyA")

    def test_digit_mapping(self):
        self.assertEqual(browser_key_code(SimpleNamespace(keysym="7")), "Digit7")

    def test_special_mapping(self):
        self.assertEqual(browser_key_code(SimpleNamespace(keysym="Return")), "Enter")
        self.assertIsNone(browser_key_code(SimpleNamespace(keysym="adiaeresis")))


if __name__ == "__main__":
    unittest.main()
