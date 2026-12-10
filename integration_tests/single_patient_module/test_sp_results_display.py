import os
import json
import shutil
from time import sleep

import pytest
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication, QDialogButtonBox, QColorDialog

from utils.software_config import SoftwareConfigResources
from utils.data_structures.UserPreferencesStructure import UserPreferencesStructure

def_loc = UserPreferencesStructure.getInstance().user_home_location


""" patient1 of the ApprovedExample samples holds the standardized report (T0/neuro_clinical_report.json) and seven
atlases, patient0 has neither. The patient is copied into the patients folder of the test location (removed before
each test) and loaded through Import patient > Raidionics, so that the edits and the final save do not touch the samples.
Loading patient1 generates the one-hot display volumes of the atlases, which takes one to a few minutes: it is loaded
twice only, the annotation test uses patient0.
"""


def load_saved_patient(qtbot, window, test_location: str, test_data_folder: str, patient_folder_name: str) -> str:
    """
    Copies the saved patient next to the other patients of the test location and loads it, returns its folder.
    """
    patient_folder = os.path.join(test_location, "patients", patient_folder_name)
    shutil.copytree(src=os.path.join(test_data_folder, 'Raidionics', "patients", patient_folder_name), dst=patient_folder)
    raidionics_filename = os.path.join(patient_folder, patient_folder_name + "_scene.raidionics")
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
    qtbot.waitUntil(lambda: SoftwareConfigResources.getInstance().get_active_patient() is not None and len(list(SoftwareConfigResources.getInstance().get_active_patient().mri_volumes.keys())) == 2, timeout=120000)
    return patient_folder


def test_tumor_characteristics_match_report(qtbot, test_location, test_data_folder, window):
    """
    The tumor characteristics widget of patient1 shows the values of the report JSON on disk.
    """
    qtbot.addWidget(window)
    patient_folder = load_saved_patient(qtbot=qtbot, window=window, test_location=test_location, test_data_folder=test_data_folder, patient_folder_name="patient1")
    with open(file=os.path.join(patient_folder, "T0", "neuro_clinical_report.json"), mode='r') as infile:
        report = json.load(fp=infile)

    results_widget = window.single_patient_widget.results_panel.get_patient_results_widget_by_index(0)
    assert results_widget.results_selector_combobox.count() == 1
    assert results_widget.results_selector_combobox.itemText(0) == "Features: Tumor - T0"
    report_widget = results_widget.results_display_stackedwidget.currentWidget()
    assert report_widget.structure_name == "Tumor"

    assert report_widget.original_space_volume_label.text() == str(round(report["Tumor"]["Patient"]["Volume (ml)"], 2)) + ' ml'
    assert report_widget.mni_space_volume_label.text() == str(round(report["Tumor"]["MNI"]["Volume (ml)"], 2)) + ' ml'
    assert report_widget.laterality_left_label.text() == str(round(report["Tumor"]["MNI"]["Location"]["Left laterality (%)"], 2)) + ' %'
    assert report_widget.laterality_right_label.text() == str(round(report["Tumor"]["MNI"]["Location"]["Right laterality (%)"], 2)) + ' %'
    assert report_widget.laterality_midline_label.text() == str(report["Tumor"]["MNI"]["Location"]["Midline crossing"])
    assert report_widget.multifocality_pieces_label.text() == str(report["Tumor"]["MNI"]["Multifocality"]["Elements"])
    # A single focus, the maximum distance is hidden
    assert report["Tumor"]["MNI"]["Multifocality"]["Elements"] == 1
    assert report_widget.multifocality_distance_label.isHidden()
    assert report_widget.resection_index_label.text() == str(round(report["Tumor"]["MNI"]["Resectability"]["Index"], 4))

    # Cortical structures: every structure with at least 1% overlap, as (name, value) pairs
    expected_cortical = []
    for atlas in report["Tumor"]["MNI"]["Cortical Profile"].keys():
        overlaps = report["Tumor"]["MNI"]["Cortical Profile"][atlas]["Overlap"]
        for s in overlaps.keys():
            if overlaps[s] >= 1.0:
                expected_cortical.append((s.replace('_', ' ').replace('-', ' '), "{:.2f} %".format(overlaps[s])))
    displayed_cortical = []
    content_layout = report_widget.corticalstructures_collapsiblegroupbox.content_layout
    for i in range(content_layout.count()):
        item = content_layout.itemAt(i)
        if item.layout() is not None:
            displayed_cortical.append((item.layout().itemAt(0).widget().text().strip(), item.layout().itemAt(1).widget().text()))
    assert len(expected_cortical) != 0
    assert ("Precentral Gyrus", "93.07 %") in displayed_cortical
    assert sorted(displayed_cortical) == sorted(expected_cortical)

    # Saving the patient, otherwise closing the window opens the (blocking) save changes dialog
    qtbot.mouseClick(results_widget.save_patient_pushbutton, Qt.MouseButton.LeftButton)


def test_atlas_listing_and_structure_display(qtbot, test_location, test_data_folder, window):
    """
    The atlas interactor lists the seven atlases of patient1 once their parent MRI volume is displayed. Then toggling
    one structure of Schaefer 7, then the whole atlas, and changing the opacity and color of the structure.
    The toggles reach the central display (overlaid volumes), the opacity and color reach the AtlasVolume and the viewer.
    One test for both, as loading patient1 is slow.
    """
    qtbot.addWidget(window)
    load_saved_patient(qtbot=qtbot, window=window, test_location=test_location, test_data_folder=test_data_folder, patient_folder_name="patient1")
    assert len(SoftwareConfigResources.getInstance().get_active_patient().get_all_atlas_volumes_uids()) == 7

    """0. Listing, the atlases are listed for the displayed MRI volume only (they all belong to the T1-CE volume)"""
    active_patient = SoftwareConfigResources.getInstance().get_active_patient()
    atlas_parent_uid = active_patient.get_atlas_by_uid(active_patient.get_all_atlas_volumes_uids()[0]).get_parent_mri_uid()
    volumes_widget = window.single_patient_widget.layers_panel.timestamp_layer_widget.get_timestamp_widget_by_visible_name("T0").volumes_collapsiblegroupbox
    for i in range(volumes_widget.get_layer_widget_length()):
        layer_widget = volumes_widget.get_layer_widget_by_index(i)
        if layer_widget.uid == atlas_parent_uid and not layer_widget.display_toggle_radiobutton.isChecked():
            qtbot.mouseClick(layer_widget.display_toggle_radiobutton, Qt.MouseButton.LeftButton)

    atlases_widget = window.single_patient_widget.layers_panel.timestamp_layer_widget.get_timestamp_widget_by_visible_name("T0").atlases_collapsiblegroupbox
    assert atlases_widget.get_layer_widget_length() == 7
    expected_names = []
    for a in SoftwareConfigResources.getInstance().get_active_patient().get_all_atlas_volumes_uids():
        expected_names.append(SoftwareConfigResources.getInstance().get_active_patient().get_atlas_by_uid(a).display_name)
    displayed_names = []
    for i in range(atlases_widget.get_layer_widget_length()):
        displayed_names.append(atlases_widget.get_layer_widget_by_index(i).display_name_lineedit.text())
    assert sorted(displayed_names) == sorted(expected_names)
    assert "Schaefer 7" in displayed_names

    # The structures listed for Schaefer 7 are the labels present in its display volume (background excluded)
    atlas_widget = atlases_widget.get_layer_widget_by_visible_name("Schaefer 7")
    atlas = SoftwareConfigResources.getInstance().get_active_patient().get_atlas_by_uid(atlas_widget.uid)
    assert len(atlas_widget.detailed_structures_collapsiblegoupbox.visible_labels) == len(atlas.visible_class_labels) - 1

    display_area = window.single_patient_widget.center_panel.display_area_widget
    structure_widgets = []
    content_layout = atlas_widget.detailed_structures_collapsiblegoupbox.content_layout
    for i in range(content_layout.count()):
        if content_layout.itemAt(i).widget() is not None:
            structure_widgets.append(content_layout.itemAt(i).widget())
    assert len(structure_widgets) == len(atlas.visible_class_labels) - 1

    """1. One structure on and off"""
    structure_widget = structure_widgets[0]
    structure_index = atlas.get_structure_index_by_name(structure_widget.structure_name)
    joint_uid = atlas_widget.uid + '_' + str(structure_index)
    with qtbot.waitSignal(window.single_patient_widget.center_panel.atlas_structure_view_toggled, timeout=5000) as blocker:
        qtbot.mouseClick(structure_widget.display_toggle_button, Qt.MouseButton.LeftButton)
    assert blocker.args == [atlas_widget.uid, structure_index, True]
    assert joint_uid in display_area.overlaid_volumes.keys()
    assert display_area.overlaid_volumes[joint_uid].max() == 1
    assert structure_widget.opacity_spinbox.isEnabled()

    """2. Opacity and color of the displayed structure"""
    with qtbot.waitSignal(window.single_patient_widget.center_panel.atlas_structure_opacity_changed, timeout=5000) as blocker:
        structure_widget.opacity_spinbox.setValue(30)
    assert blocker.args == [atlas_widget.uid, structure_index, 30]
    assert atlas.get_class_opacity_by_index(structure_index) == 30
    assert display_area.axial_viewer.overlaid_items_display_parameters[joint_uid]["opacity"] == 0.3

    new_color = QColor.fromRgb(10, 200, 30, 255)

    def pick_color():
        dialog = QApplication.activeModalWidget()
        try:
            dialog.setCurrentColor(new_color)
            dialog.accept()
        finally:
            if dialog is not None and dialog.isVisible():
                dialog.reject()

    QTimer.singleShot(500, pick_color)
    with qtbot.waitSignal(window.single_patient_widget.center_panel.atlas_structure_color_changed, timeout=10000) as blocker:
        qtbot.mouseClick(structure_widget.color_dialog_pushbutton, Qt.MouseButton.LeftButton)
    assert blocker.args[2].getRgb() == new_color.getRgb()
    assert tuple(atlas.get_class_display_color_by_index(structure_index)) == new_color.getRgb()
    assert display_area.axial_viewer.overlaid_items_display_parameters[joint_uid]["color"].getRgb() == new_color.getRgb()

    with qtbot.waitSignal(window.single_patient_widget.center_panel.atlas_structure_view_toggled, timeout=5000) as blocker:
        qtbot.mouseClick(structure_widget.display_toggle_button, Qt.MouseButton.LeftButton)
    assert blocker.args == [atlas_widget.uid, structure_index, False]
    assert joint_uid not in display_area.overlaid_volumes.keys()

    """3. The whole atlas on and off, through its eye button"""
    toggled_states = []

    def record_toggle(atlas_uid, index, state):
        toggled_states.append((atlas_uid, index, state))

    window.single_patient_widget.center_panel.atlas_structure_view_toggled.connect(record_toggle)
    qtbot.mouseClick(atlas_widget.display_toggle_button, Qt.MouseButton.LeftButton)
    assert len(toggled_states) == len(structure_widgets)
    for i in range(1, len(atlas.visible_class_labels)):
        assert atlas_widget.uid + '_' + str(i) in display_area.overlaid_volumes.keys()
    qtbot.mouseClick(atlas_widget.display_toggle_button, Qt.MouseButton.LeftButton)
    assert len(toggled_states) == 2 * len(structure_widgets)
    for i in range(1, len(atlas.visible_class_labels)):
        assert atlas_widget.uid + '_' + str(i) not in display_area.overlaid_volumes.keys()
    window.single_patient_widget.center_panel.atlas_structure_view_toggled.disconnect(record_toggle)

    qtbot.mouseClick(window.single_patient_widget.results_panel.get_patient_results_widget_by_index(0).save_patient_pushbutton, Qt.MouseButton.LeftButton)


def test_annotation_display_options(qtbot, test_location, test_data_folder, window):
    """
    Displaying the first annotation listed for patient0, then changing its opacity and color: the values reach the
    AnnotationVolume and the axial viewer, and are written in the scene file once saved.
    """
    qtbot.addWidget(window)
    patient_folder = load_saved_patient(qtbot=qtbot, window=window, test_location=test_location, test_data_folder=test_data_folder, patient_folder_name="patient0")

    annotations_widget = window.single_patient_widget.layers_panel.timestamp_layer_widget.get_timestamp_widget_by_index(0).annotations_collapsiblegroupbox
    assert annotations_widget.get_layer_widget_length() > 0
    layer_widget = annotations_widget.get_layer_widget_by_index(0)
    annotation = SoftwareConfigResources.getInstance().get_active_patient().get_annotation_by_uid(layer_widget.uid)
    display_area = window.single_patient_widget.center_panel.display_area_widget

    with qtbot.waitSignal(window.single_patient_widget.layers_panel.annotation_view_toggled, timeout=5000) as blocker:
        qtbot.mouseClick(layer_widget.display_toggle_button, Qt.MouseButton.LeftButton)
    assert blocker.args == [layer_widget.uid, True]
    assert layer_widget.uid in display_area.overlaid_volumes.keys()
    assert layer_widget.opacity_slider.isEnabled()
    assert layer_widget.opacity_slider.value() == annotation.get_display_opacity()

    with qtbot.waitSignal(window.single_patient_widget.layers_panel.annotation_opacity_changed, timeout=5000) as blocker:
        layer_widget.opacity_slider.setValue(20)
    assert blocker.args == [layer_widget.uid, 20]
    assert annotation.get_display_opacity() == 20
    assert display_area.axial_viewer.overlaid_items_display_parameters[layer_widget.uid]["opacity"] == 0.2

    new_color = QColor.fromRgb(200, 100, 0, 255)

    def pick_color():
        dialog = QApplication.activeModalWidget()
        try:
            dialog.setCurrentColor(new_color)
            dialog.accept()
        finally:
            if dialog is not None and dialog.isVisible():
                dialog.reject()

    QTimer.singleShot(500, pick_color)
    with qtbot.waitSignal(window.single_patient_widget.layers_panel.annotation_color_changed, timeout=10000):
        qtbot.mouseClick(layer_widget.color_dialogpushbutton, Qt.MouseButton.LeftButton)
    assert annotation.display_color == [200, 100, 0, 255]
    assert display_area.axial_viewer.overlaid_items_display_parameters[layer_widget.uid]["color"].getRgb() == new_color.getRgb()
    assert SoftwareConfigResources.getInstance().get_active_patient().has_unsaved_changes()

    qtbot.mouseClick(window.single_patient_widget.results_panel.get_patient_results_widget_by_index(0).save_patient_pushbutton, Qt.MouseButton.LeftButton)
    with open(file=os.path.join(patient_folder, "patient0_scene.raidionics"), mode='r') as infile:
        scene = json.load(fp=infile)
    assert scene["Annotations"][layer_widget.uid]["display_opacity"] == 20
    assert scene["Annotations"][layer_widget.uid]["display_color"] == [200, 100, 0, 255]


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
