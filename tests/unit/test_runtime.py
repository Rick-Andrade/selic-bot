
import unittest

from selicbot import __version__
from selicbot.__main__ import get_runtime_info


class TestRuntime(unittest.TestCase):

    def test_project_version(self):
        self.assertEqual(__version__, "2.0.0.dev0")

    def test_runtime_version(self):
        info = get_runtime_info()

        self.assertEqual(info["version"], __version__)

    def test_python_compatibility(self):
        info = get_runtime_info()

        version = tuple(
            int(value)
            for value in info["python"].split(".")[:2]
        )

        self.assertGreaterEqual(version, (3, 11))

    def test_runtime_information(self):
        info = get_runtime_info()

        self.assertTrue(info["system"])
        self.assertTrue(info["architecture"])
        self.assertTrue(info["executable"])


if __name__ == "__main__":
    unittest.main()
