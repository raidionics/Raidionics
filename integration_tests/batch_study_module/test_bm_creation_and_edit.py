import os
import shutil
from time import sleep

import pytest
from PySide6.QtCore import Qt

from gui.RaidionicsMainWindow import RaidionicsMainWindow
from gui.UtilsWidgets.CustomQDialog.ImportDataQDialog import ImportDataQDialog
from utils.software_config import SoftwareConfigResources
from utils.data_structures.UserPreferencesStructure import UserPreferencesStructure

def_loc = UserPreferencesStructure.getInstance().user_home_location



def test_empty_study_renaming(qtbot, test_location, window):
    """
    Creation of a new empty study followed by renaming.
    """
    qtbot.addWidget(window)
    qtbot.mouseClick(window.welcome_widget.left_panel_multiple_patients_pushbutton, Qt.MouseButton.LeftButton)
    window.batch_study_widget.studies_panel.add_empty_study_action.trigger()
    window.batch_study_widget.studies_panel.get_study_widget_by_index(0).study_name_lineedit.setText("Study1")
    qtbot.keyClick(window.batch_study_widget.studies_panel.get_study_widget_by_index(0).study_name_lineedit, Qt.Key_Enter)
    assert SoftwareConfigResources.getInstance().get_active_study().display_name == "Study1"

    qtbot.mouseClick(window.batch_study_widget.studies_panel.get_study_widget_by_index(0).save_study_pushbutton, Qt.MouseButton.LeftButton)

def test_cleanup(window):
    if window.logs_thread.isRunning():
        window.logs_thread.stop()
        sleep(2)
    UserPreferencesStructure.getInstance().user_home_location = def_loc
    UserPreferencesStructure.getInstance().disable_modal_warnings = False
    test_loc = os.path.join(os.path.dirname(os.path.realpath(__file__)), 'integrationtests')
    if os.path.exists(test_loc):
        shutil.rmtree(test_loc)
