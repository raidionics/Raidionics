import os
import json
import shutil
from time import sleep

import pytest
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QDialogButtonBox

from gui.UtilsWidgets.CustomQDialog.SavePatientChangesDialog import SavePatientChangesDialog
from utils.software_config import SoftwareConfigResources
from utils.data_structures.UserPreferencesStructure import UserPreferencesStructure

def_loc = UserPreferencesStructure.getInstance().user_home_location


""" Studies are closed with the close button of their widget (the study stays on disk), and patients are removed from
a study with the remove button of their line in the patient listing (the patient stays loaded).
Where no dialog is expected, a check is scheduled before the click and the test waits for it, a dialog showing up
anyway is recorded and rejected so that the test does not hang.
"""


def reject_unexpected_dialog(found: dict) -> None:
    dialog = QApplication.activeModalWidget()
    found["unexpected_dialog"] = dialog is not None
    if dialog is not None:
        found["unexpected_dialog_type"] = type(dialog).__name__
        dialog.reject()


def test_study_closing(qtbot, test_location, window):
    """
    Two empty studies, both closed: no dialog, the study leaves SoftwareConfigResources and the study list.
    """
    qtbot.addWidget(window)
    qtbot.mouseClick(window.welcome_widget.left_panel_multiple_patients_pushbutton, Qt.MouseButton.LeftButton)
    studies_panel = window.batch_study_widget.studies_panel
    studies_panel.add_empty_study_action.trigger()
    first_uid = SoftwareConfigResources.getInstance().get_active_study_uid()
    found = {}
    QTimer.singleShot(1000, lambda: reject_unexpected_dialog(found=found))
    studies_panel.add_empty_study_action.trigger()
    qtbot.wait(1500)
    assert not found["unexpected_dialog"]
    second_uid = SoftwareConfigResources.getInstance().get_active_study_uid()
    assert len(SoftwareConfigResources.getInstance().study_parameters) == 2
    assert first_uid != second_uid

    found = {}
    QTimer.singleShot(1000, lambda: reject_unexpected_dialog(found=found))
    qtbot.mouseClick(studies_panel.single_study_widgets[first_uid].close_study_pushbutton, Qt.MouseButton.LeftButton)
    qtbot.wait(1500)
    assert not found["unexpected_dialog"]
    assert first_uid not in SoftwareConfigResources.getInstance().study_parameters.keys()
    assert first_uid not in studies_panel.single_study_widgets.keys()
    assert SoftwareConfigResources.getInstance().get_active_study_uid() == second_uid

    found = {}
    QTimer.singleShot(1000, lambda: reject_unexpected_dialog(found=found))
    qtbot.mouseClick(studies_panel.single_study_widgets[second_uid].close_study_pushbutton, Qt.MouseButton.LeftButton)
    qtbot.wait(1500)
    assert not found["unexpected_dialog"]
    assert len(SoftwareConfigResources.getInstance().study_parameters) == 0
    assert len(studies_panel.single_study_widgets) == 0
    assert SoftwareConfigResources.getInstance().get_active_study_uid() is None


@pytest.mark.xfail(reason="GUI bug, see night_work report", strict=False)
def test_modified_study_closing_save(qtbot, test_location, window):
    """
    Closing a renamed study and answering Save in the changes dialog should write the study file and close the study.
    SingleStudyWidget.__on_study_closed (SingleStudyWidget.py:495) opens SavePatientChangesDialog, which works on the
    active patient: exec() reads get_active_patient().output_folder (AttributeError when no patient is loaded,
    SavePatientChangesDialog.py:56, so the dialog never opens) and Save saves the active patient, never the study
    (SavePatientChangesDialog.py:61). Same dialog in StudiesSidePanelWidget.py:212, 235 and 288.
    """
    qtbot.addWidget(window)
    qtbot.mouseClick(window.welcome_widget.left_panel_multiple_patients_pushbutton, Qt.MouseButton.LeftButton)
    studies_panel = window.batch_study_widget.studies_panel
    studies_panel.add_empty_study_action.trigger()
    study_uid = SoftwareConfigResources.getInstance().get_active_study_uid()
    studies_panel.single_study_widgets[study_uid].study_name_lineedit.setText("StudyRenamed")
    qtbot.keyClick(studies_panel.single_study_widgets[study_uid].study_name_lineedit, Qt.Key_Enter)
    assert SoftwareConfigResources.getInstance().get_study(study_uid).has_unsaved_changes()
    found = {}

    def save_and_close_dialog():
        dialog = QApplication.activeModalWidget()
        try:
            found["is_save_dialog"] = isinstance(dialog, SavePatientChangesDialog)
            if found["is_save_dialog"]:
                qtbot.mouseClick(dialog.exit_save_pushbutton.buttons()[0], Qt.MouseButton.LeftButton)
        finally:
            if dialog is not None and dialog.isVisible():
                dialog.reject()

    QTimer.singleShot(500, save_and_close_dialog)
    qtbot.mouseClick(studies_panel.single_study_widgets[study_uid].close_study_pushbutton, Qt.MouseButton.LeftButton)
    qtbot.wait(1000)

    study_filename = os.path.join(test_location, "studies", "studyrenamed", "studyrenamed_study.sraidionics")
    assert "is_save_dialog" in found.keys() and found["is_save_dialog"], "The save changes dialog did not open"
    assert study_uid not in SoftwareConfigResources.getInstance().study_parameters.keys()
    assert os.path.exists(study_filename)
    with open(file=study_filename, mode='r') as infile:
        study = json.load(fp=infile)
    assert study["Default"]["display_name"] == "StudyRenamed"


def test_study_patient_removal(qtbot, test_location, test_data_folder, window):
    """
    An empty study with one patient imported from a folder of NIfTI files, then removed with the remove button of its
    line: it leaves the study and the listing, but stays loaded.
    """
    qtbot.addWidget(window)
    qtbot.mouseClick(window.welcome_widget.left_panel_multiple_patients_pushbutton, Qt.MouseButton.LeftButton)
    studies_panel = window.batch_study_widget.studies_panel
    studies_panel.add_empty_study_action.trigger()
    study_uid = SoftwareConfigResources.getInstance().get_active_study_uid()

    import_dialog = studies_panel.get_study_widget_by_index(0).import_data_dialog
    import_dialog.set_parsing_mode('single')
    import_dialog.set_target_type('regular')
    import_dialog.setup_interface_from_selection(directory=os.path.join(test_data_folder, 'Raw'))
    qtbot.mouseClick(import_dialog.exit_accept_pushbutton.button(QDialogButtonBox.Ok), Qt.MouseButton.LeftButton)
    assert SoftwareConfigResources.getInstance().get_study(study_uid).get_total_included_patients() == 1
    assert window.batch_study_widget.patient_listing_panel.get_study_patient_widget_length() == 1
    patient_uid = list(SoftwareConfigResources.getInstance().get_study(study_uid).included_patients_uids.keys())[0]

    found = {}
    QTimer.singleShot(1000, lambda: reject_unexpected_dialog(found=found))
    qtbot.mouseClick(window.batch_study_widget.patient_listing_panel.get_study_patient_widget_by_index(0).patient_remove_pushbutton, Qt.MouseButton.LeftButton)
    qtbot.wait(1500)
    assert not found["unexpected_dialog"]
    assert SoftwareConfigResources.getInstance().get_study(study_uid).get_total_included_patients() == 0
    assert window.batch_study_widget.patient_listing_panel.get_study_patient_widget_length() == 0
    assert patient_uid in SoftwareConfigResources.getInstance().patients_parameters.keys()
    assert SoftwareConfigResources.getInstance().get_study(study_uid).has_unsaved_changes()

    qtbot.mouseClick(studies_panel.get_study_widget_by_index(0).save_study_pushbutton, Qt.MouseButton.LeftButton)
    assert not SoftwareConfigResources.getInstance().get_study(study_uid).has_unsaved_changes()


def test_cleanup(window):
    if window.logs_thread.isRunning():
        window.logs_thread.stop()
        sleep(2)
    UserPreferencesStructure.getInstance().user_home_location = def_loc
    UserPreferencesStructure.getInstance().disable_modal_warnings = False
    test_loc = os.path.join(os.path.dirname(os.path.realpath(__file__)), 'integrationtests')
    if os.path.exists(test_loc):
        shutil.rmtree(test_loc)
