import os
import shutil
from time import sleep

import pytest
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QDialogButtonBox

from gui.UtilsWidgets.CustomQDialog.AboutDialog import AboutDialog
from gui.UtilsWidgets.CustomQDialog.KeyboardShortcutsDialog import KeyboardShortcutsDialog
from gui.UtilsWidgets.CustomQDialog.LogsViewerDialog import LogsViewerDialog
from gui.UtilsWidgets.CustomQDialog.ResearchCommunityDialog import ResearchCommunityDialog
from gui.UtilsWidgets.CustomQDialog.ContrastAdjustmentDialog import ContrastAdjustmentDialog
from gui.UtilsWidgets.CustomQDialog.VolumeStatisticsDialog import VolumeStatisticsDialog
from gui.UtilsWidgets.CustomQDialog.DisplayDICOMMetadataDialog import DisplayMetadataDICOMDialog
from utils.software_config import SoftwareConfigResources
from utils.data_structures.UserPreferencesStructure import UserPreferencesStructure

def_loc = UserPreferencesStructure.getInstance().user_home_location


""" All the dialogs are opened with exec(), so their closing is scheduled with QTimer.singleShot before the menu action
or button is triggered. The closing function only records what it saw, the assertions are made once exec() returned.
If the close button does not work, the dialog is rejected anyway so that the test does not hang.
"""


def test_about_dialog(qtbot, test_location, window):
    """
    Help > About.
    """
    qtbot.addWidget(window)
    found = {}

    def check_and_close_dialog():
        dialog = QApplication.activeModalWidget()
        try:
            found["is_expected_dialog"] = isinstance(dialog, AboutDialog)
            found["visible"] = dialog.isVisible()
            found["title"] = dialog.windowTitle()
            found["text"] = dialog.about_label.text()
            qtbot.mouseClick(dialog.exit_close_pushbutton.button(QDialogButtonBox.Close), Qt.MouseButton.LeftButton)
            found["visible_after_close"] = dialog.isVisible()
        finally:
            if dialog is not None and dialog.isVisible():
                dialog.reject()

    QTimer.singleShot(200, check_and_close_dialog)
    window.about_action.trigger()

    assert found["is_expected_dialog"]
    assert found["visible"]
    assert found["title"] == "About Raidionics"
    assert "Raidionics" in found["text"]
    assert not found["visible_after_close"], "The Close button did not close the dialog"


def test_keyboard_shortcuts_dialog(qtbot, test_location, window):
    """
    Settings > Keyboard shortcuts.
    """
    qtbot.addWidget(window)
    found = {}

    def check_and_close_dialog():
        dialog = QApplication.activeModalWidget()
        try:
            found["is_expected_dialog"] = isinstance(dialog, KeyboardShortcutsDialog)
            found["visible"] = dialog.isVisible()
            found["title"] = dialog.windowTitle()
            found["shortcuts_count"] = dialog.shortcuts_treewidget.topLevelItemCount()
            qtbot.mouseClick(dialog.exit_close_pushbutton.button(QDialogButtonBox.Close), Qt.MouseButton.LeftButton)
            found["visible_after_close"] = dialog.isVisible()
        finally:
            if dialog is not None and dialog.isVisible():
                dialog.reject()

    QTimer.singleShot(200, check_and_close_dialog)
    window.settings_shortcuts_action.trigger()

    assert found["is_expected_dialog"]
    assert found["visible"]
    assert found["title"] == "Keyboard shortcuts"
    assert found["shortcuts_count"] > 0
    assert not found["visible_after_close"], "The Close button did not close the dialog"


def test_logs_viewer_dialog(qtbot, test_location, window):
    """
    Settings > Logs, showing the session log file.
    """
    qtbot.addWidget(window)
    found = {}

    def check_and_close_dialog():
        dialog = QApplication.activeModalWidget()
        try:
            found["is_expected_dialog"] = isinstance(dialog, LogsViewerDialog)
            found["visible"] = dialog.isVisible()
            found["title"] = dialog.windowTitle()
            found["log_filename"] = dialog.log_filename_lineedit.text()
            qtbot.mouseClick(dialog.exit_accept_pushbutton.button(QDialogButtonBox.Ok), Qt.MouseButton.LeftButton)
            found["visible_after_close"] = dialog.isVisible()
        finally:
            if dialog is not None and dialog.isVisible():
                dialog.reject()

    QTimer.singleShot(200, check_and_close_dialog)
    window.view_logs_action.trigger()

    assert found["is_expected_dialog"]
    assert found["visible"]
    assert found["title"] == "Runtime logs"
    assert found["log_filename"] == SoftwareConfigResources.getInstance().get_session_log_filename()
    assert not found["visible_after_close"], "The Ok button did not close the dialog"


def test_research_community_dialog(qtbot, test_location, window):
    """
    Help > Research community.
    """
    qtbot.addWidget(window)
    found = {}

    def check_and_close_dialog():
        dialog = QApplication.activeModalWidget()
        try:
            found["is_expected_dialog"] = isinstance(dialog, ResearchCommunityDialog)
            found["visible"] = dialog.isVisible()
            found["title"] = dialog.windowTitle()
            found["header"] = dialog.title_label.text()
            qtbot.mouseClick(dialog.exit_close_pushbutton.button(QDialogButtonBox.Close), Qt.MouseButton.LeftButton)
            found["visible_after_close"] = dialog.isVisible()
        finally:
            if dialog is not None and dialog.isVisible():
                dialog.reject()

    QTimer.singleShot(200, check_and_close_dialog)
    window.community_action.trigger()

    assert found["is_expected_dialog"]
    assert found["visible"]
    assert found["title"] == "Research community"
    assert "data used for training" in found["header"]
    assert not found["visible_after_close"], "The Close button did not close the dialog"


# Not a GUI bug: a crash cannot be marked xfail, it would kill the whole file.
@pytest.mark.skipif("QT_QPA_PLATFORM" in os.environ.keys() and os.environ["QT_QPA_PLATFORM"] == "offscreen",
                    reason="QWebEngineView.setHtml (plotly histogram) segfaults with QT_QPA_PLATFORM=offscreen")
def test_contrast_adjustment_dialog(qtbot, test_location, test_data_folder, window):
    """
    Loading patient1 from the ApprovedExample scene, displaying its first MRI volume, then opening the Contrast
    dialog of its layer widget and leaving it with Cancel (contrast unchanged).
    """
    qtbot.addWidget(window)
    qtbot.mouseClick(window.welcome_widget.left_panel_single_patient_pushbutton, Qt.MouseButton.LeftButton)
    raidionics_filename = os.path.join(test_data_folder, 'Raidionics', "patients", "patient1", "patient1_scene.raidionics")
    window.single_patient_widget.import_data_dialog.reset()
    window.single_patient_widget.import_data_dialog.set_parsing_filter("patient")
    window.single_patient_widget.import_data_dialog.setup_interface_from_files([raidionics_filename])
    qtbot.mouseClick(window.single_patient_widget.import_data_dialog.exit_accept_pushbutton.button(QDialogButtonBox.Ok), Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: len(list(SoftwareConfigResources.getInstance().get_active_patient().mri_volumes.keys())) == 2, timeout=30000)

    layer_widget = window.single_patient_widget.layers_panel.timestamp_layer_widget.get_timestamp_widget_by_visible_name("T0").volumes_collapsiblegroupbox.get_layer_widget_by_index(0)
    if not layer_widget.display_toggle_radiobutton.isChecked():
        qtbot.mouseClick(layer_widget.display_toggle_radiobutton, Qt.MouseButton.LeftButton)
    assert layer_widget.contrast_adjuster_pushbutton.isEnabled()
    mri = SoftwareConfigResources.getInstance().get_active_patient().get_mri_by_uid(layer_widget.uid)
    original_contrast = [mri.get_contrast_window_minimum(), mri.get_contrast_window_maximum()]
    found = {}

    def check_and_close_dialog():
        dialog = QApplication.activeModalWidget()
        try:
            found["is_expected_dialog"] = isinstance(dialog, ContrastAdjustmentDialog)
            found["visible"] = dialog.isVisible()
            found["title"] = dialog.windowTitle()
            found["window"] = [dialog.intensity_window_min_spinbox.value(), dialog.intensity_window_max_spinbox.value()]
            qtbot.mouseClick(dialog.exit_cancel_pushbutton.button(QDialogButtonBox.Cancel), Qt.MouseButton.LeftButton)
            found["visible_after_close"] = dialog.isVisible()
        finally:
            if dialog is not None and dialog.isVisible():
                dialog.reject()

    QTimer.singleShot(1000, check_and_close_dialog)
    qtbot.mouseClick(layer_widget.contrast_adjuster_pushbutton, Qt.MouseButton.LeftButton)

    assert found["is_expected_dialog"]
    assert found["visible"]
    assert found["title"] == "Contrast adjustment"
    assert found["window"] == original_contrast
    assert not found["visible_after_close"], "The Cancel button did not close the dialog"
    assert [mri.get_contrast_window_minimum(), mri.get_contrast_window_maximum()] == original_contrast


def test_volume_statistics_dialog(qtbot, test_location, test_data_folder, window):
    """
    Loading patient1 from the ApprovedExample scene through Import patient > Raidionics (the statistics button is only
    enabled by that path), then opening the statistics dialog from the top panel button.
    """
    qtbot.addWidget(window)
    qtbot.mouseClick(window.welcome_widget.left_panel_single_patient_pushbutton, Qt.MouseButton.LeftButton)
    raidionics_filename = os.path.join(test_data_folder, 'Raidionics', "patients", "patient1", "patient1_scene.raidionics")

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
    qtbot.waitUntil(lambda: len(list(SoftwareConfigResources.getInstance().get_active_patient().mri_volumes.keys())) == 2, timeout=30000)
    assert window.single_patient_widget.top_logo_panel_statistics_pushbutton.isEnabled()
    found = {}

    def check_and_close_dialog():
        dialog = QApplication.activeModalWidget()
        try:
            found["is_expected_dialog"] = isinstance(dialog, VolumeStatisticsDialog)
            found["visible"] = dialog.isVisible()
            found["title"] = dialog.windowTitle()
            found["volumes_count"] = dialog.volume_selector_list.count()
            found["dimension_x"] = dialog.volume_dimensions_x_value.text()
            qtbot.mouseClick(dialog.exit_close_pushbutton.button(QDialogButtonBox.Close), Qt.MouseButton.LeftButton)
            found["visible_after_close"] = dialog.isVisible()
        finally:
            if dialog is not None and dialog.isVisible():
                dialog.reject()

    QTimer.singleShot(500, check_and_close_dialog)
    qtbot.mouseClick(window.single_patient_widget.top_logo_panel_statistics_pushbutton, Qt.MouseButton.LeftButton)

    assert found["is_expected_dialog"]
    assert found["visible"]
    assert found["title"] == "Volumes statistics"
    assert found["volumes_count"] == 2
    assert found["dimension_x"] != ""
    assert not found["visible_after_close"], "The Close button did not close the dialog"


def test_dicom_metadata_dialog(qtbot, test_location, test_data_folder, dicom_resources_folder, window):
    """
    Importing the B800 series of RIDER-1125105682 from its DICOM folder (same steps as
    test_sp_creation_and_dicom_import), then picking DICOM Metadata in the options menu of its MRI layer.
    The dialog has no button, it is closed with reject().
    """
    qtbot.addWidget(window)
    qtbot.mouseClick(window.welcome_widget.left_panel_single_patient_pushbutton, Qt.MouseButton.LeftButton)
    window.single_patient_widget.results_panel.on_add_new_empty_patient()
    sample_folder = os.path.join(dicom_resources_folder, 'Raw', "DICOM", "RIDER-1125105682")
    window.single_patient_widget.import_dicom_dialog.reset_interface()
    window.single_patient_widget.import_dicom_dialog.setup_interface_from_selection(directory=sample_folder)
    study_row_index = 0
    for r in range(window.single_patient_widget.import_dicom_dialog.content_study_tablewidget.rowCount()):
        if "coffee break exam - t+0 mins" in window.single_patient_widget.import_dicom_dialog.content_study_tablewidget.item(r, 2).text():
            study_row_index = r
    item = window.single_patient_widget.import_dicom_dialog.content_study_tablewidget.item(study_row_index, 2)
    rect = window.single_patient_widget.import_dicom_dialog.content_study_tablewidget.visualItemRect(item)
    qtbot.mouseClick(window.single_patient_widget.import_dicom_dialog.content_study_tablewidget.viewport(), Qt.MouseButton.LeftButton, pos=rect.center())
    selected_row_index = 0
    for r in range(window.single_patient_widget.import_dicom_dialog.content_series_tablewidget.rowCount()):
        if "B800" in window.single_patient_widget.import_dicom_dialog.content_series_tablewidget.item(r, 2).text():
            selected_row_index = r
    rect = window.single_patient_widget.import_dicom_dialog.content_series_tablewidget.visualItemRect(window.single_patient_widget.import_dicom_dialog.content_series_tablewidget.item(selected_row_index, 2))
    qtbot.mouseClick(window.single_patient_widget.import_dicom_dialog.content_series_tablewidget.viewport(), Qt.MouseButton.LeftButton, pos=rect.center())
    qtbot.mouseDClick(window.single_patient_widget.import_dicom_dialog.content_series_tablewidget.viewport(), Qt.MouseButton.LeftButton, pos=rect.center())
    qtbot.mouseClick(window.single_patient_widget.import_dicom_dialog.exit_accept_pushbutton.button(QDialogButtonBox.Ok), Qt.MouseButton.LeftButton)
    assert len(list(SoftwareConfigResources.getInstance().get_active_patient().mri_volumes.keys())) == 1

    layer_widget = window.single_patient_widget.layers_panel.timestamp_layer_widget.get_timestamp_widget_by_index(0).volumes_collapsiblegroupbox.get_layer_widget_by_index(0)
    found = {}

    def check_and_close_dialog():
        dialog = QApplication.activeModalWidget()
        try:
            found["is_expected_dialog"] = isinstance(dialog, DisplayMetadataDICOMDialog)
            found["visible"] = dialog.isVisible()
            found["title"] = dialog.windowTitle()
            found["tags_count"] = dialog.content_tablewidget.rowCount() if found["is_expected_dialog"] else 0
            dialog.reject()
            found["visible_after_close"] = dialog.isVisible()
        finally:
            if dialog is not None and dialog.isVisible():
                dialog.reject()

    def pick_metadata_in_menu():
        menu = QApplication.activePopupWidget()
        try:
            found["menu_opened"] = menu == layer_widget.options_menu
            QTimer.singleShot(500, check_and_close_dialog)
            qtbot.mouseClick(layer_widget.options_menu, Qt.MouseButton.LeftButton, pos=layer_widget.options_menu.actionGeometry(layer_widget.options_menu_dicom_metadata).center())
        finally:
            if layer_widget.options_menu.isVisible():
                layer_widget.options_menu.close()

    QTimer.singleShot(500, pick_metadata_in_menu)
    qtbot.mouseClick(layer_widget.options_pushbutton, Qt.MouseButton.LeftButton)

    # Saving the patient, otherwise closing the window opens the (blocking) save changes dialog
    qtbot.mouseClick(window.single_patient_widget.results_panel.get_patient_results_widget_by_index(0).save_patient_pushbutton, Qt.MouseButton.LeftButton)

    assert found["menu_opened"]
    assert found["is_expected_dialog"]
    assert found["visible"]
    assert found["title"] == "DICOM Metadata"
    assert found["tags_count"] > 0
    assert not found["visible_after_close"]


@pytest.mark.xfail(reason="GUI bug, see night_work report", strict=False)
def test_dicom_metadata_after_scene_reload(qtbot, test_location, dicom_resources_folder, window):
    """
    Loading the DICOM-converted patient rider-1125105682 from its scene file, then picking DICOM Metadata in the
    options menu of its first MRI layer.
    The scene holds dicom_metadata_filepath for each volume, but MRIVolume.__reload_from_disk never reads it
    (MRIVolumeStructure.py:496), so a "No metadata is available" QMessageBox opens instead of the dialog.
    """
    qtbot.addWidget(window)
    qtbot.mouseClick(window.welcome_widget.left_panel_single_patient_pushbutton, Qt.MouseButton.LeftButton)
    raidionics_filename = os.path.join(dicom_resources_folder, 'Raidionics', "patients", "rider-1125105682", "rider-1125105682_scene.raidionics")
    window.single_patient_widget.import_data_dialog.reset()
    window.single_patient_widget.import_data_dialog.set_parsing_filter("patient")
    window.single_patient_widget.import_data_dialog.setup_interface_from_files([raidionics_filename])
    qtbot.mouseClick(window.single_patient_widget.import_data_dialog.exit_accept_pushbutton.button(QDialogButtonBox.Ok), Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: len(list(SoftwareConfigResources.getInstance().get_active_patient().mri_volumes.keys())) == 5, timeout=60000)

    layer_widget = window.single_patient_widget.layers_panel.timestamp_layer_widget.get_timestamp_widget_by_index(0).volumes_collapsiblegroupbox.get_layer_widget_by_index(0)
    found = {}

    def check_and_close_dialog():
        dialog = QApplication.activeModalWidget()
        try:
            found["is_expected_dialog"] = isinstance(dialog, DisplayMetadataDICOMDialog)
            found["tags_count"] = dialog.content_tablewidget.rowCount() if found["is_expected_dialog"] else 0
        finally:
            if dialog is not None and dialog.isVisible():
                dialog.reject()

    def pick_metadata_in_menu():
        try:
            QTimer.singleShot(500, check_and_close_dialog)
            qtbot.mouseClick(layer_widget.options_menu, Qt.MouseButton.LeftButton, pos=layer_widget.options_menu.actionGeometry(layer_widget.options_menu_dicom_metadata).center())
        finally:
            if layer_widget.options_menu.isVisible():
                layer_widget.options_menu.close()

    QTimer.singleShot(500, pick_metadata_in_menu)
    qtbot.mouseClick(layer_widget.options_pushbutton, Qt.MouseButton.LeftButton)

    # Saving the patient, otherwise closing the window opens the (blocking) save changes dialog
    qtbot.mouseClick(window.single_patient_widget.results_panel.get_patient_results_widget_by_index(0).save_patient_pushbutton, Qt.MouseButton.LeftButton)

    assert found["is_expected_dialog"], "The DICOM metadata was not reloaded from the scene"
    assert found["tags_count"] > 0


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
