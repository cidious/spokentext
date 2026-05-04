import json
import tempfile
import unittest
from pathlib import Path

import spokentext.config as config_module


class AppConfigTests(unittest.TestCase):
    def test_default_silence_timeout_is_persisted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            app_dir = Path(tmp) / "spokentext"
            config_path = app_dir / "config.json"
            old_app_dir = config_module.APP_DIR
            old_config_path = config_module.CONFIG_PATH
            try:
                config_module.APP_DIR = app_dir
                config_module.CONFIG_PATH = config_path

                cfg = config_module.AppConfig.load()
                self.assertEqual(cfg.silence_timeout_seconds, 1.0)
                payload = json.loads(config_path.read_text(encoding="utf-8"))
                self.assertEqual(payload["silence_timeout_seconds"], 1.0)
            finally:
                config_module.APP_DIR = old_app_dir
                config_module.CONFIG_PATH = old_config_path


if __name__ == "__main__":
    unittest.main()

