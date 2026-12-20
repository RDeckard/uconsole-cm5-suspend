from pathlib import Path
import runpy
import unittest

guard = runpy.run_path(str(Path(__file__).with_name("guard.py")))

class Inventory(unittest.TestCase):
    def test_internal(self):
        guard["check_nodes"](list(reversed(guard["EXPECTED"])))

    def test_unexpected(self):
        for nodes in [[], guard["EXPECTED"]+[("2","1234","abcd")]]:
            with self.assertRaises(RuntimeError):
                guard["check_nodes"](nodes)

if __name__ == "__main__":
    unittest.main()
