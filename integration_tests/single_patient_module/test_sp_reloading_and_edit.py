import os
import shutil
from time import sleep
import platform


import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialogButtonBox

from gui.RaidionicsMainWindow import RaidionicsMainWindow
from gui.UtilsWidgets.CustomQDialog.ImportDataQDialog import ImportDataQDialog
from gui.UtilsWidgets.CustomQDialog.ImportFoldersQDialog import ImportFolderLineWidget
from utils.data_structures.AnnotationStructure import AnnotationClassType
from utils.software_config import SoftwareConfigResources
from utils.data_structures.UserPreferencesStructure import UserPreferencesStructure


def_loc = UserPreferencesStructure.getInstance().user_home_location


""" Remaining tests to add:
* Should add a patient with two proper timestamps and all atlases/reports/etc...
# * Changing display space from Patient to MNI and back
"""


def test_patient_reloading_from_raidionics(qtbot, test_location, test_data_folder, window):
    """
    Simply reloading a patient saved as a .raidionics scene.
    """
    qtbot.addWidget(window)
    # Entering the single patient widget view
    qtbot.mouseClick(window.welcome_widget.left_panel_single_patient_pushbutton, Qt.MouseButton.LeftButton)

    # Importing MRI files from Import patient > Other data type (*.nii)
    # window.single_patient_widget.results_panel.add_raidionics_patient_action.trigger() <= Cannot use the actual pushbutton action as it would open the QDialog...
    raidionics_filename = os.path.join(test_data_folder, 'Raidionics', "patients", "patient1", "patient1_scene.raidionics")
    window.single_patient_widget.import_data_dialog.reset()
    window.single_patient_widget.import_data_dialog.set_parsing_filter("patient")
    window.single_patient_widget.import_data_dialog.setup_interface_from_files([raidionics_filename])
    # window.single_patient_widget.import_data_dialog.__on_exit_accept_clicked()
    qtbot.mouseClick(window.single_patient_widget.import_data_dialog.exit_accept_pushbutton.button(QDialogButtonBox.Ok), Qt.MouseButton.LeftButton)
    if platform.system() == 'Darwin' and platform.processor() != 'arm':
        sleep(1)
    else:
        sleep(5)

    assert len(list(SoftwareConfigResources.getInstance().get_active_patient().mri_volumes.keys())) == 2, "Both radiological volumes were not properly loaded internally"
    assert window.single_patient_widget.layers_panel.timestamp_layer_widget.get_timestamp_widget_by_visible_name(
        "T0").volumes_collapsiblegroupbox.get_layer_widget_length() == 2, "Both radiological volumes were not properly loaded graphically"

    # Saving the latest modifications to the patient on disk by pressing the disk icon
    qtbot.mouseClick(window.single_patient_widget.results_panel.get_patient_results_widget_by_index(0).save_patient_pushbutton, Qt.MouseButton.LeftButton)

def test_patient_raidionics_annotation_edit(qtbot, test_location, test_data_folder, window):
    """
    Simply reloading a patient saved as a .raidionics scene.
    """
    qtbot.addWidget(window)
    # Entering the single patient widget view
    qtbot.mouseClick(window.welcome_widget.left_panel_single_patient_pushbutton, Qt.MouseButton.LeftButton)

    # Importing MRI files from Import patient > Other data type (*.nii)
    # window.single_patient_widget.results_panel.add_raidionics_patient_action.trigger() <= Cannot use the actual pushbutton action as it would open the QDialog...
    raidionics_filename = os.path.join(test_data_folder, 'Raidionics', "patients", "patient1", "patient1_scene.raidionics")
    window.single_patient_widget.import_data_dialog.reset()
    window.single_patient_widget.import_data_dialog.set_parsing_filter("patient")
    window.single_patient_widget.import_data_dialog.setup_interface_from_files([raidionics_filename])
    # window.single_patient_widget.import_data_dialog.__on_exit_accept_clicked()
    qtbot.mouseClick(window.single_patient_widget.import_data_dialog.exit_accept_pushbutton.button(QDialogButtonBox.Ok), Qt.MouseButton.LeftButton)
    if platform.system() == 'Darwin' and platform.processor() != 'arm':
        sleep(1)
    else:
        sleep(5)

    # The v1.3.1 samples list the FLAIR input first (displayed after loading), the annotation names end with the
    # structure (_MRI_Brain), and both inputs have annotations (T1-CE: 3, FLAIR: 2). The previous version of the test:
    # # Changing the parent MRI for the brain annotation
    # parent_name = window.single_patient_widget.layers_panel.timestamp_layer_widget.get_timestamp_widget_by_visible_name("T0").annotations_collapsiblegroupbox.get_layer_widget_by_visible_name("7281_Case27-T1_annotation-Brain").parent_image_combobox.currentText()
    # window.single_patient_widget.layers_panel.timestamp_layer_widget.get_timestamp_widget_by_visible_name("T0").annotations_collapsiblegroupbox.get_layer_widget_by_visible_name("7281_Case27-T1_annotation-Brain").parent_image_combobox.setCurrentIndex(1)
    # radiological_uid = SoftwareConfigResources.getInstance().get_active_patient().get_mri_volume_by_display_name(parent_name).unique_id
    # assert len(SoftwareConfigResources.getInstance().get_active_patient().get_all_annotation_uids_for_radiological_volume(radiological_uid)) == 1, "The brain annotation has not been successfully transferred to the FLAIR input"
    # assert window.single_patient_widget.layers_panel.timestamp_layer_widget.get_timestamp_widget_by_visible_name("T0").annotations_collapsiblegroupbox.get_layer_widget_length() == 1, "The brain annotation has not been graphically removed from the T1-CE input"

    # # Swapping to FLAIR display and deleting the brain annotation
    # qtbot.mouseClick(window.single_patient_widget.layers_panel.timestamp_layer_widget.get_timestamp_widget_by_index(
    #     0).volumes_collapsiblegroupbox.get_layer_widget_by_index(1).display_toggle_radiobutton, Qt.MouseButton.LeftButton)
    # assert window.single_patient_widget.layers_panel.timestamp_layer_widget.get_timestamp_widget_by_visible_name(
    #     "T0").annotations_collapsiblegroupbox.get_layer_widget_length() == 1, "The brain annotation has not been graphically transferred to the FLAIR input"
    # window.single_patient_widget.layers_panel.timestamp_layer_widget.get_timestamp_widget_by_visible_name("T0").annotations_collapsiblegroupbox.get_layer_widget_by_visible_name(
    #     "1319_Case27-T1_annotation-Brain").remove_contextual_action.trigger()
    # assert len(SoftwareConfigResources.getInstance().get_active_patient().get_all_annotation_volumes_uids()) == 1, "The brain annotation has not been successfully deleted"
    # assert window.single_patient_widget.layers_panel.timestamp_layer_widget.get_timestamp_widget_by_visible_name(
    #     "T0").annotations_collapsiblegroupbox.get_layer_widget_length() == 0, "The brain annotation has not been graphically deleted from the FLAIR input"

    # # Swapping back to the T1-CE image and triggering deletion (should delete all associated content)
    # qtbot.mouseClick(window.single_patient_widget.layers_panel.timestamp_layer_widget.get_timestamp_widget_by_index(
    #     0).volumes_collapsiblegroupbox.get_layer_widget_by_index(0).display_toggle_radiobutton, Qt.MouseButton.LeftButton)
    # window.single_patient_widget.layers_panel.timestamp_layer_widget.get_timestamp_widget_by_visible_name("T0").volumes_collapsiblegroupbox.get_layer_widget_by_index(0).delete_layer_action.trigger()
    # assert window.single_patient_widget.layers_panel.timestamp_layer_widget.get_timestamp_widget_by_visible_name(
    #     "T0").volumes_collapsiblegroupbox.get_layer_widget_length() == 1, "Not just the FLAIR radiological volume remains graphically after T1-CE input deletion"
    # assert window.single_patient_widget.layers_panel.timestamp_layer_widget.get_timestamp_widget_by_visible_name(
    #     "T0").annotations_collapsiblegroupbox.get_layer_widget_length() == 0, "Not all annotations were removed graphically after T1-CE input deletion"
    # assert window.single_patient_widget.layers_panel.timestamp_layer_widget.get_timestamp_widget_by_visible_name(
    #     "T0").atlases_collapsiblegroupbox.get_layer_widget_length() == 0, "Not all atlases were removed graphically after T1-CE input deletion"
    # assert len(
    #     SoftwareConfigResources.getInstance().get_active_patient().get_all_mri_volumes_uids()) == 1, "Not just the FLAIR radiological volume remains internally after T1-CE input deletion"
    # assert len(
    #     SoftwareConfigResources.getInstance().get_active_patient().get_all_annotation_volumes()) == 0, "Not all annotation volumes were removed internally after T1-CE input deletion"
    # assert len(
    #     SoftwareConfigResources.getInstance().get_active_patient().get_all_annotation_volumes()) == 0, "Not all annotation volumes were removed internally after T1-CE input deletion"
    # assert len(
    #     SoftwareConfigResources.getInstance().get_active_patient().get_all_atlas_volumes_uids()) == 0, "Not all atlas volumes were removed internally after T1-CE input deletion"

    timestamp_widget = window.single_patient_widget.layers_panel.timestamp_layer_widget.get_timestamp_widget_by_visible_name(name="T0")
    # Displaying the T1-CE input, then changing the parent MRI for its brain annotation to the FLAIR input
    qtbot.mouseClick(timestamp_widget.volumes_collapsiblegroupbox.get_layer_widget_by_visible_name(name="2307_Case27-T1").display_toggle_radiobutton, Qt.MouseButton.LeftButton)
    assert timestamp_widget.annotations_collapsiblegroupbox.get_layer_widget_length() == 3, "The T1-CE annotations are not all displayed"
    parent_combobox = timestamp_widget.annotations_collapsiblegroupbox.get_layer_widget_by_visible_name(name="7281_Case27-T1_annotation-Brain_MRI_Brain").parent_image_combobox
    parent_combobox.setCurrentIndex(parent_combobox.findText("1895_Case27-FLAIR"))
    radiological_uid = SoftwareConfigResources.getInstance().get_active_patient().get_mri_volume_by_display_name(display_name="1895_Case27-FLAIR").unique_id
    assert len(SoftwareConfigResources.getInstance().get_active_patient().get_all_annotation_uids_for_radiological_volume(radiological_uid=radiological_uid)) == 3, "The brain annotation has not been successfully transferred to the FLAIR input"
    assert timestamp_widget.annotations_collapsiblegroupbox.get_layer_widget_length() == 2, "The brain annotation has not been graphically removed from the T1-CE input"

    # Swapping to FLAIR display and deleting the brain annotation
    qtbot.mouseClick(timestamp_widget.volumes_collapsiblegroupbox.get_layer_widget_by_visible_name(name="1895_Case27-FLAIR").display_toggle_radiobutton, Qt.MouseButton.LeftButton)
    assert timestamp_widget.annotations_collapsiblegroupbox.get_layer_widget_length() == 3, "The brain annotation has not been graphically transferred to the FLAIR input"
    timestamp_widget.annotations_collapsiblegroupbox.get_layer_widget_by_visible_name(name="7281_Case27-T1_annotation-Brain_MRI_Brain").remove_contextual_action.trigger()
    assert len(SoftwareConfigResources.getInstance().get_active_patient().get_all_annotation_volumes_uids()) == 4, "The brain annotation has not been successfully deleted"
    assert timestamp_widget.annotations_collapsiblegroupbox.get_layer_widget_length() == 2, "The brain annotation has not been graphically deleted from the FLAIR input"

    # Swapping back to the T1-CE image and triggering deletion (should delete all associated content)
    qtbot.mouseClick(timestamp_widget.volumes_collapsiblegroupbox.get_layer_widget_by_visible_name(name="2307_Case27-T1").display_toggle_radiobutton, Qt.MouseButton.LeftButton)
    timestamp_widget.volumes_collapsiblegroupbox.get_layer_widget_by_visible_name(name="2307_Case27-T1").delete_layer_action.trigger()
    assert timestamp_widget.volumes_collapsiblegroupbox.get_layer_widget_length() == 1, "Not just the FLAIR radiological volume remains graphically after T1-CE input deletion"
    assert timestamp_widget.annotations_collapsiblegroupbox.get_layer_widget_length() == 2, "Not just the FLAIR annotations remain graphically after T1-CE input deletion"
    assert timestamp_widget.atlases_collapsiblegroupbox.get_layer_widget_length() == 0, "Not all atlases were removed graphically after T1-CE input deletion"
    assert len(SoftwareConfigResources.getInstance().get_active_patient().get_all_mri_volumes_uids()) == 1, "Not just the FLAIR radiological volume remains internally after T1-CE input deletion"
    assert len(SoftwareConfigResources.getInstance().get_active_patient().get_all_annotation_volumes()) == 2, "Not just the FLAIR annotations remain internally after T1-CE input deletion"
    assert len(SoftwareConfigResources.getInstance().get_active_patient().get_all_atlas_volumes_uids()) == 0, "Not all atlas volumes were removed internally after T1-CE input deletion"

    # Saving the latest modifications to the patient on disk by pressing the disk icon
    qtbot.mouseClick(window.single_patient_widget.results_panel.get_patient_results_widget_by_index(0).save_patient_pushbutton, Qt.MouseButton.LeftButton)

def test_cleanup(window):
    if window.logs_thread.isRunning():
        window.logs_thread.stop()
        sleep(2)
    UserPreferencesStructure.getInstance().user_home_location = def_loc
    UserPreferencesStructure.getInstance().disable_modal_warnings = False
    test_loc = os.path.join(os.path.dirname(os.path.realpath(__file__)), 'integrationtests')
    if os.path.exists(test_loc):
        shutil.rmtree(test_loc)
