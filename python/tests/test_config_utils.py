import os
import tempfile
import unittest

from unittest.mock import patch

from depinus.config_utils import persist_config_setting, read_config


class PersistConfigSettingTest(unittest.TestCase):

    def test_no_blank_line_at_end_of_file(self):
        with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, {'DEPINUS_HOME': home}):
            path = os.path.join(home, 'depinus.conf')
            with open(path, 'w') as f:
                f.write('[Settings]\ntempo = 1\n\n[Network]\nport = 1770\n\n')

            persist_config_setting('Settings', 'tempo', '2')

            with open(path) as f:
                self.assertEqual(f.read(), '[Settings]\ntempo = 2\n\n[Network]\nport = 1770\n')
            self.assertEqual(read_config()['Settings']['tempo'], '2')


if __name__ == '__main__':
    unittest.main()
