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


""" patient0 of the ApprovedExample samples (no atlas, quick to load) is copied into the patients folder of the test
location (removed before each test) and loaded through Import patient > Raidionics. Renaming it is the modification:
the patient folder and its scene file are renamed on disk at once (patients/patientrenamed/patientrenamed_scene.raidionics),
but the scene content keeps the old display name (Patient0) until the patient is saved.
The SavePatientChangesDialog is opened with exec(), its answer is scheduled with QTimer.singleShot before the click.
Where no dialog is expected, a check is scheduled before the click and the test waits for it, a dialog showing up
anyway is recorded and rejected so that the test does not hang.
"""


def load_patient0(qtbot, window, test_location: str, test_data_folder: str) -> str:
    """
    Copies patient0 next to the other patients of the test location and loads it, returns its unique id.
    """
    patient_folder = os.path.join(test_location, "patients", "patient0")
    shutil.copytree(src=os.path.join(test_data_folder, 'Raidionics', "patients", "patient0"), dst=patient_folder)
    raidionics_filename = os.path.join(patient_folder, "patient0_scene.raidionics")
    qtbot.mouseClick(window.welcome_widget.left_panel_single_patient_pushbutton, Qt.MouseButton.LeftButton)

    def fill_and_accept_import_dialog():
        dialog = QApplication.activeModalWidget()
        try:
            dialog.setup_interface_from_files([raidionics_filename])
            qtbot.mouseClick(dialog.exit_accept_pushbutton.button(QDialogButtonBox.Ok), Qt.MouseButton.LeftButton)
        finally:
            if dialog is not None and dialog.isVisible():
                dialog.reject()

    QTimer.singleShot(200, fill_and_accept_import_dialog)
    window.single_patient_widget.results_panel.add_raidionics_patient_action.trigger()
    qtbot.waitUntil(lambda: SoftwareConfigResources.getInstance().get_active_patient() is not None and len(list(SoftwareConfigResources.getInstance().get_active_patient().mri_volumes.keys())) == 2, timeout=60000)
    return SoftwareConfigResources.getInstance().get_active_patient_uid()


def rename_patient(qtbot, window, patient_uid: str, new_name: str) -> None:
    """
    Renaming through the name line edit of the patient widget (the patient must be the active one).
    """
    name_lineedit = window.single_patient_widget.results_panel.patient_results_widgets[patient_uid].patient_name_lineedit
    name_lineedit.setText(new_name)
    qtbot.keyClick(name_lineedit, Qt.Key_Enter)
    assert SoftwareConfigResources.getInstance().get_patient(patient_uid).display_name == new_name
    assert SoftwareConfigResources.getInstance().get_patient(patient_uid).has_unsaved_changes()


def read_scene_display_name(scene_filename: str) -> str:
    with open(file=scene_filename, mode='r') as infile:
        scene = json.load(fp=infile)
    return scene["Parameters"]["Default"]["display_name"]


def answer_save_changes_dialog(qtbot, found: dict, answer: str) -> None:
    """
    Records what the active modal widget is, then clicks Save, Don't save or Cancel.
    """
    dialog = QApplication.activeModalWidget()
    try:
        found["is_save_dialog"] = isinstance(dialog, SavePatientChangesDialog)
        found["destination"] = dialog.destination_folder_lineedit.text()
        if answer == "save":
            qtbot.mouseClick(dialog.exit_save_pushbutton.buttons()[0], Qt.MouseButton.LeftButton)
        elif answer == "discard":
            qtbot.mouseClick(dialog.exit_dontsave_pushbutton.buttons()[0], Qt.MouseButton.LeftButton)
        else:
            qtbot.mouseClick(dialog.exit_cancel_pushbutton.buttons()[0], Qt.MouseButton.LeftButton)
        found["visible_after_answer"] = dialog.isVisible()
    finally:
        if dialog is not None and dialog.isVisible():
            dialog.reject()


def reject_unexpected_dialog(found: dict) -> None:
    dialog = QApplication.activeModalWidget()
    found["unexpected_dialog"] = dialog is not None
    if dialog is not None:
        found["unexpected_dialog_type"] = type(dialog).__name__
        dialog.reject()


def test_patient_deletion(qtbot, test_location, test_data_folder, window):
    """
    patient0 and a new empty patient, both deleted with the close button of their widget: no dialog, the patient leaves
    SoftwareConfigResources and the patient list, its folder stays on disk.
    """
    qtbot.addWidget(window)
    patient0_uid = load_patient0(qtbot=qtbot, window=window, test_location=test_location, test_data_folder=test_data_folder)
    results_panel = window.single_patient_widget.results_panel
    found = {}
    QTimer.singleShot(1000, lambda: reject_unexpected_dialog(found=found))
    results_panel.add_empty_patient_action.trigger()
    qtbot.wait(1500)
    assert not found["unexpected_dialog"]
    assert results_panel.get_patient_results_widget_size() == 2
    empty_uid = SoftwareConfigResources.getInstance().get_active_patient_uid()
    assert empty_uid != patient0_uid

    """1. Deleting the non-active patient0"""
    found = {}
    QTimer.singleShot(1000, lambda: reject_unexpected_dialog(found=found))
    qtbot.mouseClick(results_panel.patient_results_widgets[patient0_uid].close_patient_pushbutton, Qt.MouseButton.LeftButton)
    qtbot.wait(1500)
    assert not found["unexpected_dialog"]
    assert patient0_uid not in SoftwareConfigResources.getInstance().patients_parameters.keys()
    assert patient0_uid not in results_panel.patient_results_widgets.keys()
    assert results_panel.get_patient_results_widget_size() == 1
    assert SoftwareConfigResources.getInstance().get_active_patient_uid() == empty_uid
    assert os.path.exists(os.path.join(test_location, "patients", "patient0", "patient0_scene.raidionics"))

    """2. Deleting the last (active) patient"""
    found = {}
    QTimer.singleShot(1000, lambda: reject_unexpected_dialog(found=found))
    qtbot.mouseClick(results_panel.patient_results_widgets[empty_uid].close_patient_pushbutton, Qt.MouseButton.LeftButton)
    qtbot.wait(1500)
    assert not found["unexpected_dialog"]
    assert SoftwareConfigResources.getInstance().is_patient_list_empty()
    assert results_panel.get_patient_results_widget_size() == 0
    assert SoftwareConfigResources.getInstance().get_active_patient_uid() is None


def test_modified_patient_deletion_cancel_and_discard(qtbot, test_location, test_data_folder, window):
    """
    Closing the renamed patient0: Cancel keeps it, Don't save removes it without writing the scene file.
    """
    qtbot.addWidget(window)
    patient0_uid = load_patient0(qtbot=qtbot, window=window, test_location=test_location, test_data_folder=test_data_folder)
    rename_patient(qtbot=qtbot, window=window, patient_uid=patient0_uid, new_name="PatientRenamed")
    scene_filename = os.path.join(test_location, "patients", "patientrenamed", "patientrenamed_scene.raidionics")
    assert read_scene_display_name(scene_filename=scene_filename) == "Patient0"
    results_panel = window.single_patient_widget.results_panel

    found = {}
    QTimer.singleShot(500, lambda: answer_save_changes_dialog(qtbot=qtbot, found=found, answer="cancel"))
    qtbot.mouseClick(results_panel.patient_results_widgets[patient0_uid].close_patient_pushbutton, Qt.MouseButton.LeftButton)
    assert found["is_save_dialog"]
    assert found["destination"] == os.path.join(test_location, "patients", "patientrenamed")
    assert not found["visible_after_answer"]
    assert patient0_uid in SoftwareConfigResources.getInstance().patients_parameters.keys()
    assert results_panel.get_patient_results_widget_size() == 1
    assert SoftwareConfigResources.getInstance().get_patient(patient0_uid).has_unsaved_changes()

    found = {}
    QTimer.singleShot(500, lambda: answer_save_changes_dialog(qtbot=qtbot, found=found, answer="discard"))
    qtbot.mouseClick(results_panel.patient_results_widgets[patient0_uid].close_patient_pushbutton, Qt.MouseButton.LeftButton)
    assert found["is_save_dialog"]
    assert not found["visible_after_answer"]
    assert SoftwareConfigResources.getInstance().is_patient_list_empty()
    assert results_panel.get_patient_results_widget_size() == 0
    assert read_scene_display_name(scene_filename=scene_filename) == "Patient0"


def test_modified_patient_deletion_save(qtbot, test_location, test_data_folder, window):
    """
    Closing the renamed patient0 with Save: the scene file holds the new name, the patient is removed.
    """
    qtbot.addWidget(window)
    patient0_uid = load_patient0(qtbot=qtbot, window=window, test_location=test_location, test_data_folder=test_data_folder)
    rename_patient(qtbot=qtbot, window=window, patient_uid=patient0_uid, new_name="PatientRenamed")
    scene_filename = os.path.join(test_location, "patients", "patientrenamed", "patientrenamed_scene.raidionics")
    results_panel = window.single_patient_widget.results_panel

    found = {}
    QTimer.singleShot(500, lambda: answer_save_changes_dialog(qtbot=qtbot, found=found, answer="save"))
    qtbot.mouseClick(results_panel.patient_results_widgets[patient0_uid].close_patient_pushbutton, Qt.MouseButton.LeftButton)
    assert found["is_save_dialog"]
    assert not found["visible_after_answer"]
    assert SoftwareConfigResources.getInstance().is_patient_list_empty()
    assert results_panel.get_patient_results_widget_size() == 0
    assert read_scene_display_name(scene_filename=scene_filename) == "PatientRenamed"


def test_switch_patient_with_unsaved_changes(qtbot, test_location, test_data_folder, window):
    """
    patient0 renamed, then a click on the header of the empty patient: Cancel keeps patient0 active, Don't save
    switches without writing the scene file.
    The window is shown, the patient header only reports a selection when its content becomes visible.
    """
    qtbot.addWidget(window)
    window.show()
    patient0_uid = load_patient0(qtbot=qtbot, window=window, test_location=test_location, test_data_folder=test_data_folder)
    results_panel = window.single_patient_widget.results_panel
    results_panel.add_empty_patient_action.trigger()
    empty_uid = SoftwareConfigResources.getInstance().get_active_patient_uid()
    # The layout shows the new patient widgets through a queued call
    qtbot.waitUntil(lambda: results_panel.patient_results_widgets[patient0_uid].isVisible() and results_panel.patient_results_widgets[empty_uid].isVisible(), timeout=5000)
    qtbot.mouseClick(results_panel.patient_results_widgets[patient0_uid].header, Qt.MouseButton.LeftButton)
    assert SoftwareConfigResources.getInstance().get_active_patient_uid() == patient0_uid
    rename_patient(qtbot=qtbot, window=window, patient_uid=patient0_uid, new_name="PatientRenamed")
    scene_filename = os.path.join(test_location, "patients", "patientrenamed", "patientrenamed_scene.raidionics")

    found = {}
    QTimer.singleShot(500, lambda: answer_save_changes_dialog(qtbot=qtbot, found=found, answer="cancel"))
    qtbot.mouseClick(results_panel.patient_results_widgets[empty_uid].header, Qt.MouseButton.LeftButton)
    assert found["is_save_dialog"]
    assert not found["visible_after_answer"]
    assert SoftwareConfigResources.getInstance().get_active_patient_uid() == patient0_uid
    assert SoftwareConfigResources.getInstance().get_patient(patient0_uid).has_unsaved_changes()
    assert not results_panel.patient_results_widgets[empty_uid].content_widget.isVisible()

    found = {}
    QTimer.singleShot(500, lambda: answer_save_changes_dialog(qtbot=qtbot, found=found, answer="discard"))
    qtbot.mouseClick(results_panel.patient_results_widgets[empty_uid].header, Qt.MouseButton.LeftButton)
    assert found["is_save_dialog"]
    assert SoftwareConfigResources.getInstance().get_active_patient_uid() == empty_uid
    assert not SoftwareConfigResources.getInstance().get_patient(patient0_uid).has_unsaved_changes()
    assert read_scene_display_name(scene_filename=scene_filename) == "Patient0"


def test_switch_patient_with_save(qtbot, test_location, test_data_folder, window):
    """
    patient0 renamed, then a click on the header of the empty patient and Save: the scene file holds the new name and
    the empty patient becomes active.
    """
    qtbot.addWidget(window)
    window.show()
    patient0_uid = load_patient0(qtbot=qtbot, window=window, test_location=test_location, test_data_folder=test_data_folder)
    results_panel = window.single_patient_widget.results_panel
    results_panel.add_empty_patient_action.trigger()
    empty_uid = SoftwareConfigResources.getInstance().get_active_patient_uid()
    qtbot.waitUntil(lambda: results_panel.patient_results_widgets[patient0_uid].isVisible() and results_panel.patient_results_widgets[empty_uid].isVisible(), timeout=5000)
    qtbot.mouseClick(results_panel.patient_results_widgets[patient0_uid].header, Qt.MouseButton.LeftButton)
    assert SoftwareConfigResources.getInstance().get_active_patient_uid() == patient0_uid
    rename_patient(qtbot=qtbot, window=window, patient_uid=patient0_uid, new_name="PatientRenamed")
    scene_filename = os.path.join(test_location, "patients", "patientrenamed", "patientrenamed_scene.raidionics")

    found = {}
    QTimer.singleShot(500, lambda: answer_save_changes_dialog(qtbot=qtbot, found=found, answer="save"))
    qtbot.mouseClick(results_panel.patient_results_widgets[empty_uid].header, Qt.MouseButton.LeftButton)
    assert found["is_save_dialog"]
    assert SoftwareConfigResources.getInstance().get_active_patient_uid() == empty_uid
    assert not SoftwareConfigResources.getInstance().get_patient(patient0_uid).has_unsaved_changes()
    assert read_scene_display_name(scene_filename=scene_filename) == "PatientRenamed"


def test_close_window_with_unsaved_changes(qtbot, test_location, test_data_folder, window):
    """
    patient0 renamed, then closing the main window: Cancel keeps the window open, Save writes the scene file and closes.
    """
    qtbot.addWidget(window)
    window.show()
    patient0_uid = load_patient0(qtbot=qtbot, window=window, test_location=test_location, test_data_folder=test_data_folder)
    rename_patient(qtbot=qtbot, window=window, patient_uid=patient0_uid, new_name="PatientRenamed")
    scene_filename = os.path.join(test_location, "patients", "patientrenamed", "patientrenamed_scene.raidionics")

    found = {}
    QTimer.singleShot(500, lambda: answer_save_changes_dialog(qtbot=qtbot, found=found, answer="cancel"))
    closed = window.close()
    assert found["is_save_dialog"]
    assert not closed
    assert window.isVisible()
    assert read_scene_display_name(scene_filename=scene_filename) == "Patient0"

    found = {}
    QTimer.singleShot(500, lambda: answer_save_changes_dialog(qtbot=qtbot, found=found, answer="save"))
    closed = window.close()
    assert found["is_save_dialog"]
    assert closed
    assert not window.isVisible()
    assert read_scene_display_name(scene_filename=scene_filename) == "PatientRenamed"


def test_close_window_discard_changes(qtbot, test_location, test_data_folder, window):
    """
    patient0 renamed, then closing the main window with Don't save: the window closes, the scene file is not written.
    """
    qtbot.addWidget(window)
    window.show()
    patient0_uid = load_patient0(qtbot=qtbot, window=window, test_location=test_location, test_data_folder=test_data_folder)
    rename_patient(qtbot=qtbot, window=window, patient_uid=patient0_uid, new_name="PatientRenamed")
    scene_filename = os.path.join(test_location, "patients", "patientrenamed", "patientrenamed_scene.raidionics")

    found = {}
    QTimer.singleShot(500, lambda: answer_save_changes_dialog(qtbot=qtbot, found=found, answer="discard"))
    closed = window.close()
    assert found["is_save_dialog"]
    assert closed
    assert read_scene_display_name(scene_filename=scene_filename) == "Patient0"


def test_close_window_cancel_keeps_log_reader(qtbot, test_location, test_data_folder, window):
    """
    Cancelling the closing of the main window should leave the application as it was.
    RaidionicsMainWindow.closeEvent stops the log reader thread even when the closing is cancelled
    (RaidionicsMainWindow.py:78), so the [Software error] popups are no longer shown afterwards.
    """
    qtbot.addWidget(window)
    window.show()
    patient0_uid = load_patient0(qtbot=qtbot, window=window, test_location=test_location, test_data_folder=test_data_folder)
    rename_patient(qtbot=qtbot, window=window, patient_uid=patient0_uid, new_name="PatientRenamed")
    assert window.logs_thread.isRunning()

    found = {}
    QTimer.singleShot(500, lambda: answer_save_changes_dialog(qtbot=qtbot, found=found, answer="cancel"))
    closed = window.close()
    # Saving the patient, otherwise closing the window at teardown opens the (blocking) save changes dialog
    qtbot.mouseClick(window.single_patient_widget.results_panel.patient_results_widgets[patient0_uid].save_patient_pushbutton, Qt.MouseButton.LeftButton)

    assert found["is_save_dialog"]
    assert not closed
    assert window.logs_thread.isRunning(), "The log reader thread was stopped although the closing was cancelled"


def test_cleanup(window):
    """
    To delete the temporary resources needed for running the different tests and to prevent Core dumped error when
    the window object will be destroyed (manually stopping running threads)
    """
    if window.logs_thread.isRunning():
        window.logs_thread.stop()
        sleep(2)
    UserPreferencesStructure.getInstance().user_home_location = def_loc
    UserPreferencesStructure.getInstance().disable_modal_warnings = False
    test_loc = os.path.join(os.path.dirname(os.path.realpath(__file__)), 'integrationtests')
    if os.path.exists(test_loc):
        shutil.rmtree(test_loc)
