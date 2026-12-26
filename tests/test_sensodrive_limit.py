import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PyQt5.QtWidgets import QApplication


class SensoDriveLimitTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        cls.application = QApplication.instance() or QApplication([])

    def test_a_third_sensodrive_is_refused(self):
        from modules.hardwaremanager import hardwaremanager_dialog
        from modules.hardwaremanager.hardwaremanager_inputtypes import HardwareInputTypes

        # the settings of an input hold the value of its type, not the enum
        inputs = {name: SimpleNamespace(input_type=HardwareInputTypes.SENSODRIVE.value) for name in ('SensoDrive_1', 'SensoDrive_2')}
        dialog = Mock()
        dialog.module_manager.module_settings.inputs = inputs
        dialog._input_type_dialog.combo_hardware_inputtype.itemData.return_value = HardwareInputTypes.SENSODRIVE

        with patch.object(hardwaremanager_dialog, 'msg_box') as msg_box:
            hardwaremanager_dialog.HardwareManagerDialog._hardware_input_selected(dialog)

        msg_box.exec.assert_called_once()
        dialog.module_manager.add_hardware_input.assert_not_called()


if __name__ == '__main__':
    unittest.main()
