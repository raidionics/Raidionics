import os
import json
import shutil
from time import sleep

import pytest
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QDialogButtonBox

from gui.UtilsWidgets.CustomQDialog.SoftwareSettingsDialog import SoftwareSettingsDialog
from utils.data_structures.UserPreferencesStructure import UserPreferencesStructure

def_loc = UserPreferencesStructure.getInstance().user_home_location


""" Preferences not tested:
* Model purge button: deletes the whole models folder (behind a QMessageBox), not a preference.
* Home directory through a mouse click: opens a native QFileDialog, the test sets the line edit text instead (same textChanged path).
* Segmentation refinement type combobox: a single item (Dilation) and not connected to any preference.
"""


@pytest.fixture
def preferences_snapshot():
    """
    The preferences file before the test, written back and parsed again after the test so that the next tests start
    from the same preferences.
    """
    preferences_filename = UserPreferencesStructure.getInstance().preferences_filename
    with open(file=preferences_filename, mode='r') as infile:
        original_preferences = json.load(fp=infile)
    yield original_preferences
    with open(file=preferences_filename, mode='w') as outfile:
        json.dump(obj=original_preferences, fp=outfile, indent=4, sort_keys=True)
    UserPreferencesStructure.getInstance()._UserPreferencesStructure__parse_preferences()


def read_preferences_file() -> dict:
    with open(file=UserPreferencesStructure.getInstance().preferences_filename, mode='r') as infile:
        preferences = json.load(fp=infile)
    return preferences


def reload_preferences_from_file() -> None:
    """
    The in-memory preferences are set back to the defaults, then the file saved before the reset is parsed again.
    OBS: __parse_preferences is private, reached through its mangled name.
    """
    saved_preferences = read_preferences_file()
    UserPreferencesStructure.getInstance().reset()
    with open(file=UserPreferencesStructure.getInstance().preferences_filename, mode='w') as outfile:
        json.dump(obj=saved_preferences, fp=outfile, indent=4, sort_keys=True)
    UserPreferencesStructure.getInstance()._UserPreferencesStructure__parse_preferences()


def test_settings_dialog_navigation(qtbot, test_location, window, preferences_snapshot):
    """
    Opening the settings from the menu (Ctrl+P), visiting each page, then closing with Cancel.
    """
    qtbot.addWidget(window)
    found = {}

    def browse_and_close_settings():
        dialog = QApplication.activeModalWidget()
        try:
            found["is_settings_dialog"] = isinstance(dialog, SoftwareSettingsDialog)
            found["title"] = dialog.windowTitle()
            found["visible"] = dialog.isVisible()
            pages = []
            qtbot.mouseClick(dialog.processing_options_pushbutton, Qt.MouseButton.LeftButton)
            pages.append(dialog.options_stackedwidget.currentWidget() == dialog.processing_options_widget)
            qtbot.mouseClick(dialog.processing_segmentation_options_pushbutton, Qt.MouseButton.LeftButton)
            pages.append(dialog.options_stackedwidget.currentWidget() == dialog.processing_segmentation_options_widget)
            qtbot.mouseClick(dialog.processing_reporting_options_pushbutton, Qt.MouseButton.LeftButton)
            pages.append(dialog.options_stackedwidget.currentWidget() == dialog.processing_reporting_options_widget)
            qtbot.mouseClick(dialog.appearance_options_pushbutton, Qt.MouseButton.LeftButton)
            pages.append(dialog.options_stackedwidget.currentWidget() == dialog.appearance_options_widget)
            qtbot.mouseClick(dialog.default_options_pushbutton, Qt.MouseButton.LeftButton)
            pages.append(dialog.options_stackedwidget.currentWidget() == dialog.default_options_widget)
            found["pages"] = pages
            qtbot.mouseClick(dialog.exit_cancel_pushbutton.button(QDialogButtonBox.Cancel), Qt.MouseButton.LeftButton)
            found["visible_after_cancel"] = dialog.isVisible()
        finally:
            if dialog is not None and dialog.isVisible():
                dialog.reject()

    QTimer.singleShot(200, browse_and_close_settings)
    window.settings_preferences_action.trigger()

    assert found["is_settings_dialog"]
    assert found["title"] == "Settings"
    assert found["visible"]
    assert found["pages"] == [True, True, True, True, True], "A menu button did not display its settings page"
    assert not found["visible_after_cancel"], "The Cancel button did not close the dialog"


def test_settings_inputs_outputs(qtbot, test_location, window, preferences_snapshot):
    """
    Toggling the five checkboxes of the Inputs / Outputs page.
    """
    qtbot.addWidget(window)
    original_manual_sequences = UserPreferencesStructure.getInstance().use_manual_sequences
    original_manual_annotations = UserPreferencesStructure.getInstance().use_manual_annotations
    original_stripped_inputs = UserPreferencesStructure.getInstance().use_stripped_inputs
    original_registered_inputs = UserPreferencesStructure.getInstance().use_registered_inputs
    original_rtstruct = UserPreferencesStructure.getInstance().export_results_as_rtstruct

    def edit_and_close_settings():
        dialog = QApplication.activeModalWidget()
        try:
            qtbot.mouseClick(dialog.processing_options_pushbutton, Qt.MouseButton.LeftButton)
            qtbot.mouseClick(dialog.processing_options_use_sequences_checkbox, Qt.MouseButton.LeftButton)
            qtbot.mouseClick(dialog.processing_options_use_annotations_checkbox, Qt.MouseButton.LeftButton)
            qtbot.mouseClick(dialog.processing_options_use_stripped_inputs_checkbox, Qt.MouseButton.LeftButton)
            qtbot.mouseClick(dialog.processing_options_use_registered_inputs_checkbox, Qt.MouseButton.LeftButton)
            qtbot.mouseClick(dialog.processing_options_export_results_rtstruct_checkbox, Qt.MouseButton.LeftButton)
            qtbot.mouseClick(dialog.exit_accept_pushbutton.button(QDialogButtonBox.Ok), Qt.MouseButton.LeftButton)
        finally:
            if dialog is not None and dialog.isVisible():
                dialog.reject()

    QTimer.singleShot(200, edit_and_close_settings)
    window.settings_preferences_action.trigger()

    assert UserPreferencesStructure.getInstance().use_manual_sequences == (not original_manual_sequences)
    assert UserPreferencesStructure.getInstance().use_manual_annotations == (not original_manual_annotations)
    assert UserPreferencesStructure.getInstance().use_stripped_inputs == (not original_stripped_inputs)
    assert UserPreferencesStructure.getInstance().use_registered_inputs == (not original_registered_inputs)
    assert UserPreferencesStructure.getInstance().export_results_as_rtstruct == (not original_rtstruct)

    preferences = read_preferences_file()
    assert preferences['Processing']['use_manual_sequences'] == (not original_manual_sequences)
    assert preferences['Processing']['use_manual_annotations'] == (not original_manual_annotations)
    assert preferences['Processing']['use_stripped_inputs'] == (not original_stripped_inputs)
    assert preferences['Processing']['use_registered_inputs'] == (not original_registered_inputs)
    assert preferences['Processing']['export_results_as_rtstruct'] == (not original_rtstruct)

    reload_preferences_from_file()
    assert UserPreferencesStructure.getInstance().use_manual_sequences == (not original_manual_sequences)
    assert UserPreferencesStructure.getInstance().use_manual_annotations == (not original_manual_annotations)
    assert UserPreferencesStructure.getInstance().use_stripped_inputs == (not original_stripped_inputs)
    assert UserPreferencesStructure.getInstance().use_registered_inputs == (not original_registered_inputs)
    assert UserPreferencesStructure.getInstance().export_results_as_rtstruct == (not original_rtstruct)


@pytest.mark.xfail(reason="GUI bug, see night_work report", strict=False)
def test_settings_segmentation_refinement(qtbot, test_location, window, preferences_snapshot):
    """
    Ticking the segmentation refinement checkbox.
    The slot stores the raw stateChanged int (2) instead of a bool (SoftwareSettingsDialog.py:1434).
    """
    qtbot.addWidget(window)
    UserPreferencesStructure.getInstance().perform_segmentation_refinement = False

    def edit_and_close_settings():
        dialog = QApplication.activeModalWidget()
        try:
            qtbot.mouseClick(dialog.processing_segmentation_options_pushbutton, Qt.MouseButton.LeftButton)
            qtbot.mouseClick(dialog.processing_options_segmentation_refinement_checkbox, Qt.MouseButton.LeftButton)
            qtbot.mouseClick(dialog.exit_accept_pushbutton.button(QDialogButtonBox.Ok), Qt.MouseButton.LeftButton)
        finally:
            if dialog is not None and dialog.isVisible():
                dialog.reject()

    QTimer.singleShot(200, edit_and_close_settings)
    window.settings_preferences_action.trigger()

    assert UserPreferencesStructure.getInstance().perform_segmentation_refinement is True
    assert read_preferences_file()['Processing']['perform_segmentation_refinement'] is True
    reload_preferences_from_file()
    assert UserPreferencesStructure.getInstance().perform_segmentation_refinement is True


def test_settings_segmentation_dilation_percentage(qtbot, test_location, window, preferences_snapshot):
    """
    Raising the dilation percentage by two steps (of 5%) with the keyboard, refinement being enabled beforehand.
    """
    qtbot.addWidget(window)
    UserPreferencesStructure.getInstance().perform_segmentation_refinement = True
    UserPreferencesStructure.getInstance().segmentation_refinement_dilation_percentage = 10

    def edit_and_close_settings():
        dialog = QApplication.activeModalWidget()
        try:
            qtbot.mouseClick(dialog.processing_segmentation_options_pushbutton, Qt.MouseButton.LeftButton)
            qtbot.keyClick(dialog.processing_options_segmentation_refinement_dilation_threshold_spinbox, Qt.Key_Up)
            qtbot.keyClick(dialog.processing_options_segmentation_refinement_dilation_threshold_spinbox, Qt.Key_Up)
            qtbot.mouseClick(dialog.exit_accept_pushbutton.button(QDialogButtonBox.Ok), Qt.MouseButton.LeftButton)
        finally:
            if dialog is not None and dialog.isVisible():
                dialog.reject()

    QTimer.singleShot(200, edit_and_close_settings)
    window.settings_preferences_action.trigger()

    assert UserPreferencesStructure.getInstance().segmentation_refinement_dilation_percentage == 20
    assert read_preferences_file()['Processing']['SegmentationRefinement']['dilation_percentage'] == 20
    reload_preferences_from_file()
    assert UserPreferencesStructure.getInstance().segmentation_refinement_dilation_percentage == 20


@pytest.mark.xfail(reason="GUI bug, see night_work report", strict=False)
def test_settings_segmentation_runtime(qtbot, test_location, window, preferences_snapshot):
    """
    Test-time augmentation and model ensembling widgets.
    Their signals are connected to nothing (SoftwareSettingsDialog.py:493-524), so the preferences never change.
    """
    qtbot.addWidget(window)
    UserPreferencesStructure.getInstance().segmentation_runtime_tta = False
    UserPreferencesStructure.getInstance().segmentation_runtime_ensembling = False

    def edit_and_close_settings():
        dialog = QApplication.activeModalWidget()
        try:
            qtbot.mouseClick(dialog.processing_segmentation_options_pushbutton, Qt.MouseButton.LeftButton)
            qtbot.mouseClick(dialog.processing_options_segmentation_models_tta_checkbox, Qt.MouseButton.LeftButton)
            qtbot.keyClick(dialog.processing_options_segmentation_models_tta_selector_spinbox, Qt.Key_Up)
            dialog.processing_options_segmentation_models_tta_combination_combobox.setCurrentIndex(1)
            qtbot.mouseClick(dialog.processing_options_segmentation_models_ensembling_checkbox, Qt.MouseButton.LeftButton)
            dialog.processing_options_segmentation_models_ensembling_combination_combobox.setCurrentIndex(1)
            qtbot.mouseClick(dialog.exit_accept_pushbutton.button(QDialogButtonBox.Ok), Qt.MouseButton.LeftButton)
        finally:
            if dialog is not None and dialog.isVisible():
                dialog.reject()

    QTimer.singleShot(200, edit_and_close_settings)
    window.settings_preferences_action.trigger()

    assert UserPreferencesStructure.getInstance().segmentation_runtime_tta is True
    assert UserPreferencesStructure.getInstance().segmentation_runtime_tta_iterations == 2
    assert UserPreferencesStructure.getInstance().segmentation_runtime_tta_strategy == "maximum"
    assert UserPreferencesStructure.getInstance().segmentation_runtime_ensembling is True
    assert UserPreferencesStructure.getInstance().segmentation_runtime_ensembling_strategy == "maximum"
    preferences = read_preferences_file()
    assert preferences['Processing']['Runtime']['segmentation_runtime_tta'] is True
    assert preferences['Processing']['Runtime']['segmentation_runtime_ensembling_strategy'] == "maximum"


def test_settings_reporting(qtbot, test_location, window, preferences_snapshot):
    """
    Unticking one atlas of each kind, then flipping the three compute checkboxes (atlases first, as the compute
    checkboxes disable them).
    """
    qtbot.addWidget(window)
    UserPreferencesStructure.getInstance().compute_cortical_structures = True
    UserPreferencesStructure.getInstance().cortical_structures_list = ["MNI", "Schaefer7", "Schaefer17", "Harvard-Oxford"]
    UserPreferencesStructure.getInstance().compute_subcortical_structures = True
    UserPreferencesStructure.getInstance().subcortical_structures_list = ["BCB", "BrainGrid"]
    UserPreferencesStructure.getInstance().compute_braingrid_structures = True
    UserPreferencesStructure.getInstance().braingrid_structures_list = ["Voxels"]

    def edit_and_close_settings():
        dialog = QApplication.activeModalWidget()
        try:
            qtbot.mouseClick(dialog.processing_reporting_options_pushbutton, Qt.MouseButton.LeftButton)
            qtbot.mouseClick(dialog.corticalstructures_schaefer17_checkbox, Qt.MouseButton.LeftButton)
            qtbot.mouseClick(dialog.subcorticalstructures_bcb_checkbox, Qt.MouseButton.LeftButton)
            qtbot.mouseClick(dialog.braingridstructures_voxels_checkbox, Qt.MouseButton.LeftButton)
            qtbot.mouseClick(dialog.processing_options_compute_corticalstructures_checkbox, Qt.MouseButton.LeftButton)
            qtbot.mouseClick(dialog.processing_options_compute_subcorticalstructures_checkbox, Qt.MouseButton.LeftButton)
            qtbot.mouseClick(dialog.processing_options_compute_braingridstructures_checkbox, Qt.MouseButton.LeftButton)
            qtbot.mouseClick(dialog.exit_accept_pushbutton.button(QDialogButtonBox.Ok), Qt.MouseButton.LeftButton)
        finally:
            if dialog is not None and dialog.isVisible():
                dialog.reject()

    QTimer.singleShot(200, edit_and_close_settings)
    window.settings_preferences_action.trigger()

    assert UserPreferencesStructure.getInstance().cortical_structures_list == ["MNI", "Schaefer7", "Harvard-Oxford"]
    assert UserPreferencesStructure.getInstance().subcortical_structures_list == ["BrainGrid"]
    assert UserPreferencesStructure.getInstance().braingrid_structures_list == []
    assert UserPreferencesStructure.getInstance().compute_cortical_structures is False
    assert UserPreferencesStructure.getInstance().compute_subcortical_structures is False
    assert UserPreferencesStructure.getInstance().compute_braingrid_structures is False

    preferences = read_preferences_file()
    assert preferences['Processing']['Reporting']['cortical_structures_list'] == ["MNI", "Schaefer7", "Harvard-Oxford"]
    assert preferences['Processing']['Reporting']['subcortical_structures_list'] == ["BrainGrid"]
    assert preferences['Processing']['Reporting']['braingrid_structures_list'] == []
    assert preferences['Processing']['Reporting']['compute_cortical_structures'] is False
    assert preferences['Processing']['Reporting']['compute_subcortical_structures'] is False
    assert preferences['Processing']['Reporting']['compute_braingrid_structures'] is False

    reload_preferences_from_file()
    assert UserPreferencesStructure.getInstance().cortical_structures_list == ["MNI", "Schaefer7", "Harvard-Oxford"]
    assert UserPreferencesStructure.getInstance().subcortical_structures_list == ["BrainGrid"]
    assert UserPreferencesStructure.getInstance().braingrid_structures_list == []
    assert UserPreferencesStructure.getInstance().compute_cortical_structures is False
    assert UserPreferencesStructure.getInstance().compute_subcortical_structures is False
    assert UserPreferencesStructure.getInstance().compute_braingrid_structures is False


@pytest.mark.xfail(reason="GUI bug, see night_work report", strict=False)
def test_settings_reporting_mni_reticked(qtbot, test_location, window, preferences_snapshot):
    """
    Unticking then ticking again the MNI cortical atlas.
    The slot assigns the result of list.append (None) to the list (SoftwareSettingsDialog.py:1472).
    """
    qtbot.addWidget(window)
    UserPreferencesStructure.getInstance().compute_cortical_structures = True
    UserPreferencesStructure.getInstance().cortical_structures_list = ["MNI", "Schaefer7", "Schaefer17", "Harvard-Oxford"]

    def edit_and_close_settings():
        dialog = QApplication.activeModalWidget()
        try:
            qtbot.mouseClick(dialog.processing_reporting_options_pushbutton, Qt.MouseButton.LeftButton)
            qtbot.mouseClick(dialog.corticalstructures_mni_checkbox, Qt.MouseButton.LeftButton)
            qtbot.mouseClick(dialog.corticalstructures_mni_checkbox, Qt.MouseButton.LeftButton)
            qtbot.mouseClick(dialog.exit_accept_pushbutton.button(QDialogButtonBox.Ok), Qt.MouseButton.LeftButton)
        finally:
            if dialog is not None and dialog.isVisible():
                dialog.reject()

    QTimer.singleShot(200, edit_and_close_settings)
    window.settings_preferences_action.trigger()

    assert UserPreferencesStructure.getInstance().cortical_structures_list is not None
    assert sorted(UserPreferencesStructure.getInstance().cortical_structures_list) == sorted(["MNI", "Schaefer7", "Schaefer17", "Harvard-Oxford"])
    assert sorted(read_preferences_file()['Processing']['Reporting']['cortical_structures_list']) == sorted(["MNI", "Schaefer7", "Schaefer17", "Harvard-Oxford"])


def test_settings_display_space(qtbot, test_location, window, preferences_snapshot):
    """
    Changing the display space from Patient to MNI with the combobox (no patient loaded, the interface reload on
    closing has nothing to do).
    """
    qtbot.addWidget(window)
    UserPreferencesStructure.getInstance().display_space = "Patient"

    def edit_and_close_settings():
        dialog = QApplication.activeModalWidget()
        try:
            qtbot.mouseClick(dialog.appearance_options_pushbutton, Qt.MouseButton.LeftButton)
            dialog.display_space_combobox.setCurrentIndex(1)
            qtbot.mouseClick(dialog.exit_accept_pushbutton.button(QDialogButtonBox.Ok), Qt.MouseButton.LeftButton)
        finally:
            if dialog is not None and dialog.isVisible():
                dialog.reject()

    QTimer.singleShot(200, edit_and_close_settings)
    window.settings_preferences_action.trigger()

    assert UserPreferencesStructure.getInstance().display_space == "MNI"
    assert read_preferences_file()['Display']['display_space'] == "MNI"
    reload_preferences_from_file()
    assert UserPreferencesStructure.getInstance().display_space == "MNI"


@pytest.mark.xfail(reason="GUI bug, see night_work report", strict=False)
def test_settings_dark_mode(qtbot, test_location, window, preferences_snapshot):
    """
    Ticking the dark mode checkbox. The values are read while the dialog is open, then the box is unticked again so
    that the palette of the later tests stays the regular one.
    The slot stores the raw stateChanged int (2) instead of a bool (SoftwareSettingsDialog.py:1567).
    """
    qtbot.addWidget(window)
    UserPreferencesStructure.getInstance().use_dark_mode = False
    found = {}

    def edit_and_close_settings():
        dialog = QApplication.activeModalWidget()
        try:
            qtbot.mouseClick(dialog.appearance_options_pushbutton, Qt.MouseButton.LeftButton)
            qtbot.mouseClick(dialog.dark_mode_checkbox, Qt.MouseButton.LeftButton)
            found["checked"] = dialog.dark_mode_checkbox.isChecked()
            found["preference"] = UserPreferencesStructure.getInstance().use_dark_mode
            found["file"] = read_preferences_file()
            qtbot.mouseClick(dialog.dark_mode_checkbox, Qt.MouseButton.LeftButton)
            qtbot.mouseClick(dialog.exit_accept_pushbutton.button(QDialogButtonBox.Ok), Qt.MouseButton.LeftButton)
        finally:
            if dialog is not None and dialog.isVisible():
                dialog.reject()

    QTimer.singleShot(200, edit_and_close_settings)
    window.settings_preferences_action.trigger()

    assert found["checked"]
    assert found["preference"] is True
    assert found["file"]['Appearance']['dark_mode'] is True


@pytest.mark.xfail(reason="GUI bug, see night_work report", strict=False)
def test_settings_modal_warnings_initial_state(qtbot, test_location, window, preferences_snapshot):
    """
    The window fixture disables the modal warnings, the checkbox should show it.
    The checkbox is initialised from use_dark_mode (SoftwareSettingsDialog.py:449).
    """
    qtbot.addWidget(window)
    UserPreferencesStructure.getInstance().use_dark_mode = False
    UserPreferencesStructure.getInstance().disable_modal_warnings = True
    found = {}

    def read_and_close_settings():
        dialog = QApplication.activeModalWidget()
        try:
            qtbot.mouseClick(dialog.appearance_options_pushbutton, Qt.MouseButton.LeftButton)
            found["checked"] = dialog.modal_message_prompt_checkbox.isChecked()
            qtbot.mouseClick(dialog.exit_cancel_pushbutton.button(QDialogButtonBox.Cancel), Qt.MouseButton.LeftButton)
        finally:
            if dialog is not None and dialog.isVisible():
                dialog.reject()

    QTimer.singleShot(200, read_and_close_settings)
    window.settings_preferences_action.trigger()

    assert found["checked"], "The modal warnings checkbox does not show the stored preference"


@pytest.mark.xfail(reason="GUI bug, see night_work report", strict=False)
def test_settings_modal_warnings_toggle(qtbot, test_location, window, preferences_snapshot):
    """
    Ticking the modal warnings checkbox (unticked when the dialog opens).
    The slot compares the int state with Qt.Checked, an enum, never equal in PySide6 (SoftwareSettingsDialog.py:1583),
    so the preference is always set to False.
    """
    qtbot.addWidget(window)
    UserPreferencesStructure.getInstance().use_dark_mode = False
    UserPreferencesStructure.getInstance().disable_modal_warnings = False

    def edit_and_close_settings():
        dialog = QApplication.activeModalWidget()
        try:
            qtbot.mouseClick(dialog.appearance_options_pushbutton, Qt.MouseButton.LeftButton)
            qtbot.mouseClick(dialog.modal_message_prompt_checkbox, Qt.MouseButton.LeftButton)
            qtbot.mouseClick(dialog.exit_accept_pushbutton.button(QDialogButtonBox.Ok), Qt.MouseButton.LeftButton)
        finally:
            if dialog is not None and dialog.isVisible():
                dialog.reject()

    QTimer.singleShot(200, edit_and_close_settings)
    window.settings_preferences_action.trigger()

    assert UserPreferencesStructure.getInstance().disable_modal_warnings is True
    assert read_preferences_file()['Appearance']['disable_modal_warnings'] is True
    reload_preferences_from_file()
    assert UserPreferencesStructure.getInstance().disable_modal_warnings is True


def test_settings_home_directory(qtbot, test_location, window, preferences_snapshot):
    """
    Changing the home directory. A click on the line edit opens a native QFileDialog, which then sets the text: the
    test sets the text directly.
    """
    qtbot.addWidget(window)
    new_home = os.path.join(test_location, "other_home")
    os.makedirs(new_home, exist_ok=True)

    def edit_and_close_settings():
        dialog = QApplication.activeModalWidget()
        try:
            dialog.home_directory_lineedit.setText(new_home)
            qtbot.mouseClick(dialog.exit_accept_pushbutton.button(QDialogButtonBox.Ok), Qt.MouseButton.LeftButton)
        finally:
            if dialog is not None and dialog.isVisible():
                dialog.reject()

    QTimer.singleShot(200, edit_and_close_settings)
    window.settings_preferences_action.trigger()

    assert UserPreferencesStructure.getInstance().user_home_location == new_home
    assert read_preferences_file()['System']['user_home_location'] == new_home
    reload_preferences_from_file()
    assert UserPreferencesStructure.getInstance().user_home_location == new_home


@pytest.mark.xfail(reason="GUI bug, see night_work report", strict=False)
def test_settings_model_update(qtbot, test_location, window, preferences_snapshot):
    """
    Ticking the models update checkbox (no download happens here, the flag is only read when a model is fetched).
    The slot stores the raw stateChanged int (2) instead of a bool (SoftwareSettingsDialog.py:1327).
    """
    qtbot.addWidget(window)
    UserPreferencesStructure.getInstance().active_model_update = False

    def edit_and_close_settings():
        dialog = QApplication.activeModalWidget()
        try:
            qtbot.mouseClick(dialog.model_update_checkbox, Qt.MouseButton.LeftButton)
            qtbot.mouseClick(dialog.exit_accept_pushbutton.button(QDialogButtonBox.Ok), Qt.MouseButton.LeftButton)
        finally:
            if dialog is not None and dialog.isVisible():
                dialog.reject()

    QTimer.singleShot(200, edit_and_close_settings)
    window.settings_preferences_action.trigger()

    assert UserPreferencesStructure.getInstance().active_model_update is True
    assert read_preferences_file()['Models']['active_update'] is True
    reload_preferences_from_file()
    assert UserPreferencesStructure.getInstance().active_model_update is True


@pytest.mark.xfail(reason="GUI bug, see night_work report", strict=False)
def test_settings_reset(qtbot, test_location, window, preferences_snapshot):
    """
    Changing two preferences then pressing the reset button: preferences and widgets back to the defaults.
    The slot uses processing_options_segmentation_models_selector_combobox, whose creation is commented out
    (SoftwareSettingsDialog.py:1366-1368), hence an AttributeError in the middle of the widgets update.
    """
    qtbot.addWidget(window)
    UserPreferencesStructure.getInstance().display_space = "MNI"
    UserPreferencesStructure.getInstance().use_stripped_inputs = True
    found = {}

    def reset_and_close_settings():
        dialog = QApplication.activeModalWidget()
        try:
            qtbot.mouseClick(dialog.reset_settings_pushbutton, Qt.MouseButton.LeftButton)
            found["display_space_combobox"] = dialog.display_space_combobox.currentText()
            found["stripped_inputs_checkbox"] = dialog.processing_options_use_stripped_inputs_checkbox.isChecked()
            qtbot.mouseClick(dialog.exit_accept_pushbutton.button(QDialogButtonBox.Ok), Qt.MouseButton.LeftButton)
        finally:
            if dialog is not None and dialog.isVisible():
                dialog.reject()

    QTimer.singleShot(200, reset_and_close_settings)
    window.settings_preferences_action.trigger()

    assert UserPreferencesStructure.getInstance().display_space == "Patient"
    assert UserPreferencesStructure.getInstance().use_stripped_inputs is False
    assert read_preferences_file()['Display']['display_space'] == "Patient"
    assert found["display_space_combobox"] == "Patient"
    assert found["stripped_inputs_checkbox"] is False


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
