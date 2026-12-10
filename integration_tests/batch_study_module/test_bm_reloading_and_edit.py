import os
import shutil
from time import sleep

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialogButtonBox

from gui.RaidionicsMainWindow import RaidionicsMainWindow
from gui.UtilsWidgets.CustomQDialog.ImportDataQDialog import ImportDataQDialog
from utils.software_config import SoftwareConfigResources
from utils.data_structures.UserPreferencesStructure import UserPreferencesStructure

def_loc = UserPreferencesStructure.getInstance().user_home_location


"""
Remaining tests to add:
* Import patient and jump to patient view and assert that the MRIs are correctly displayed (not working now)
* Having two studies and switching from one to the other does not refresh the two other panels...
"""


def test_study_reloading(qtbot, test_location, test_data_folder, window):
    """
    Reloading of an existing study based off nifti files.
    """
    qtbot.addWidget(window)

    # Entering the batch study widget view
    qtbot.mouseClick(window.welcome_widget.left_panel_multiple_patients_pushbutton, Qt.MouseButton.LeftButton)

    # Importing existing study from Add study > Existing study (*.sraidionics)
    # window.batch_study_widget.results_panel.add_existing_study_actionadd_raidionics_patient_action.trigger() <= Cannot use the actual pushbutton action as it would open the QDialog...
    raidionics_filename = os.path.join(test_data_folder, 'Raidionics', "studies", "study1", "study1_study.sraidionics")
    window.batch_study_widget.import_data_dialog.reset()
    window.batch_study_widget.import_data_dialog.set_parsing_filter("study")
    window.batch_study_widget.import_data_dialog.setup_interface_from_files([raidionics_filename])
    # window.batch_study_widget.import_data_dialog.__on_exit_accept_clicked()
    qtbot.mouseClick(window.batch_study_widget.import_data_dialog.exit_accept_pushbutton.button(QDialogButtonBox.Ok), Qt.MouseButton.LeftButton)
    sleep(10)
    assert len(list(SoftwareConfigResources.getInstance().get_active_study().included_patients_uids.keys())) == 2

def test_multiple_study_reloading_and_switching(qtbot, test_location, test_data_folder, window):
    """
    Reloading of a multiple existing studies and swapping between them to ensure that all content widgets
    are properly updated based on the displayed study.
    """
    qtbot.addWidget(window)

    # Entering the batch study widget view
    qtbot.mouseClick(window.welcome_widget.left_panel_multiple_patients_pushbutton, Qt.MouseButton.LeftButton)

def test_cleanup(window):
    if window.logs_thread.isRunning():
        window.logs_thread.stop()
        sleep(2)
    UserPreferencesStructure.getInstance().user_home_location = def_loc
    UserPreferencesStructure.getInstance().disable_modal_warnings = False
    test_loc = os.path.join(os.path.dirname(os.path.realpath(__file__)), 'integrationtests')
    if os.path.exists(test_loc):
        shutil.rmtree(test_loc)
