import os
import json
import shutil
import logging
from time import sleep

import pytest
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QDialogButtonBox

from utils.software_config import SoftwareConfigResources
from utils.data_structures.UserPreferencesStructure import UserPreferencesStructure

def_loc = UserPreferencesStructure.getInstance().user_home_location


""" longitudinal-case of the ApprovedExample samples is a saved patient with three timestamps (T0 preop from visit-001,
T1 and T2 postop from visit-100 and visit-101), four MRI volumes per timestamp, 24 annotations (manual labels, all of
class Tumor after the import, and automatic results), the clinical reports of T0 and T1 and a surgical report.
The TC, TCE and NEC labels of T1 and T2 are empty (complete resection). The patient is copied into the patients folder of
the test location (removed before each test) and loaded through Import patient > Raidionics, so that the saves do not
touch the samples. No model is run.
"""


def import_scene(qtbot, window, scene_filename: str) -> str:
    """
    Import patient > Raidionics with the given scene file, returns the unique id of the loaded patient.
    """
    def fill_and_accept_import_dialog():
        dialog = QApplication.activeModalWidget()
        try:
            dialog.setup_interface_from_files([scene_filename])
            qtbot.mouseClick(dialog.exit_accept_pushbutton.button(QDialogButtonBox.Ok), Qt.MouseButton.LeftButton)
        finally:
            if dialog is not None and dialog.isVisible():
                dialog.reject()

    QTimer.singleShot(200, fill_and_accept_import_dialog)
    window.single_patient_widget.results_panel.add_raidionics_patient_action.trigger()
    qtbot.waitUntil(lambda: SoftwareConfigResources.getInstance().get_active_patient() is not None and len(list(SoftwareConfigResources.getInstance().get_active_patient().mri_volumes.keys())) == 12, timeout=180000)
    qtbot.waitUntil(lambda: window.single_patient_widget.layers_panel.timestamp_layer_widget.timestamp_selector_combobox.count() == 3, timeout=60000)
    return SoftwareConfigResources.getInstance().get_active_patient_uid()


def load_longitudinal_case(qtbot, window, test_location: str, test_data_folder: str) -> str:
    """
    Copies the saved patient next to the other patients of the test location and loads it, returns its folder.
    """
    patient_folder = os.path.join(test_location, "patients", "longitudinal-case")
    shutil.copytree(src=os.path.join(test_data_folder, 'Raidionics', "patients", "longitudinal-case"), dst=patient_folder)
    qtbot.mouseClick(window.welcome_widget.left_panel_single_patient_pushbutton, Qt.MouseButton.LeftButton)
    import_scene(qtbot=qtbot, window=window, scene_filename=os.path.join(patient_folder, "raw-longitudinal-case_scene.raidionics"))
    return patient_folder


def display_mri(qtbot, window, timestamp_name: str, mri_uid: str):
    """
    Selects the timestamp, displays the MRI volume through its layer widget, returns the timestamp widget.
    """
    timestamps_widget = window.single_patient_widget.layers_panel.timestamp_layer_widget
    timestamps_widget.timestamp_selector_combobox.setCurrentIndex(timestamps_widget.timestamp_selector_combobox.findText(timestamp_name))
    timestamp_widget = timestamps_widget.get_timestamp_widget_by_visible_name(name=timestamp_name)
    volumes_widget = timestamp_widget.volumes_collapsiblegroupbox
    for i in range(volumes_widget.get_layer_widget_length()):
        layer_widget = volumes_widget.get_layer_widget_by_index(index=i)
        if layer_widget.uid == mri_uid and not layer_widget.display_toggle_radiobutton.isChecked():
            qtbot.mouseClick(layer_widget.display_toggle_radiobutton, Qt.MouseButton.LeftButton)
    return timestamp_widget


def test_scene_reload_counts(qtbot, test_location, test_data_folder, window, caplog):
    """
    The scene reloads with 3 timestamps, 12 MRI volumes and 24 annotations, internally and in the layers panel (the
    annotations are listed for the displayed MRI volume, so each volume is displayed in turn).
    """
    qtbot.addWidget(window)
    caplog.set_level(level=logging.WARNING)
    patient_folder = load_longitudinal_case(qtbot=qtbot, window=window, test_location=test_location, test_data_folder=test_data_folder)
    patient = SoftwareConfigResources.getInstance().get_active_patient()
    assert len(patient.get_all_timestamps_uids()) == 3
    assert len(patient.get_all_mri_volumes_uids()) == 12
    assert len(patient.get_all_annotation_volumes_uids()) == 24
    assert len(patient.reportings) == 3

    timestamps_widget = window.single_patient_widget.layers_panel.timestamp_layer_widget
    displayed_timestamps = []
    for i in range(timestamps_widget.timestamp_selector_combobox.count()):
        displayed_timestamps.append(timestamps_widget.timestamp_selector_combobox.itemText(i))
    assert displayed_timestamps == ["T0", "T1", "T2"]

    expected_annotations = {"T0": 8, "T1": 10, "T2": 6}
    total_mri = 0
    total_annotations = 0
    for ts in ["T0", "T1", "T2"]:
        ts_mri_uids = patient.get_all_mri_volumes_for_timestamp(timestamp_uid=ts)
        assert len(ts_mri_uids) == 4
        ts_annotations = 0
        for m in ts_mri_uids:
            timestamp_widget = display_mri(qtbot=qtbot, window=window, timestamp_name=ts, mri_uid=m)
            assert timestamp_widget.volumes_collapsiblegroupbox.get_layer_widget_length() == 4
            displayed_uids = []
            for i in range(timestamp_widget.annotations_collapsiblegroupbox.get_layer_widget_length()):
                displayed_uids.append(timestamp_widget.annotations_collapsiblegroupbox.get_layer_widget_by_index(index=i).uid)
            assert sorted(displayed_uids) == sorted(patient.get_all_annotations_for_mri(mri_volume_uid=m))
            ts_annotations = ts_annotations + len(displayed_uids)
        assert ts_annotations == expected_annotations[ts]
        total_mri = total_mri + timestamp_widget.volumes_collapsiblegroupbox.get_layer_widget_length()
        total_annotations = total_annotations + ts_annotations
    assert total_mri == 12
    assert total_annotations == 24

    # visit-001 is in BraTS space (240x240x155), visit-100 and visit-101 in MNI space (182x218x182)
    assert patient.get_mri_by_uid(mri_uid="7910_input-000-t1gd").display_volume.shape != patient.get_mri_by_uid(mri_uid="9299_input-100-t1gd").display_volume.shape
    errors = []
    for r in caplog.records:
        if r.levelno >= logging.ERROR:
            errors.append(r.getMessage())
    assert errors == []

    qtbot.mouseClick(window.single_patient_widget.results_panel.get_patient_results_widget_by_index(0).save_patient_pushbutton, Qt.MouseButton.LeftButton)
    assert os.path.exists(os.path.join(patient_folder, "raw-longitudinal-case_scene.raidionics"))


def test_surgical_report_display(qtbot, test_location, test_data_folder, window):
    """
    The Surgical entry of the results panel shows the values of neuro_surgical_report.json, the null values keep their
    placeholder.
    """
    qtbot.addWidget(window)
    patient_folder = load_longitudinal_case(qtbot=qtbot, window=window, test_location=test_location, test_data_folder=test_data_folder)
    with open(file=os.path.join(patient_folder, "neuro_surgical_report.json"), mode='r') as infile:
        report = json.load(fp=infile)

    results_widget = window.single_patient_widget.results_panel.get_patient_results_widget_by_index(0)
    index = results_widget.results_selector_combobox.findText("Surgical")
    assert index != -1
    results_widget.results_selector_combobox.setCurrentIndex(index)
    report_widget = results_widget.results_display_stackedwidget.currentWidget()
    assert type(report_widget).__name__ == "SurgicalReportingWidget"

    assert report_widget.preoperative_tumor_volume_label.text() == str(round(report["tumor_preop_volume"], 3)) + ' ml'
    assert report_widget.preoperative_tumor_volume_label.text() == "23.85 ml"
    assert report_widget.postoperative_tumor_volume_label.text() == str(round(report["tumor_postop_volume"], 3)) + ' ml'
    assert report_widget.tumor_volume_change_label.text() == str(round(report["eor"], 2)) + ' %'
    assert report_widget.tumor_volume_change_label.text() == "99.92 %"
    assert report_widget.resection_category_label.text() == report["resection_category"]
    assert report_widget.preoperative_brain_volume_label.text() == str(round(report["brain_preop_volume"], 3)) + ' ml'
    assert report_widget.postoperative_brain_volume_label.text() == str(round(report["brain_postop_volume"], 3)) + ' ml'
    assert report_widget.postoperative_cavity_volume_label.text() == str(round(report["cavity_postop_volume"], 3)) + ' ml'
    assert report_widget.preoperative_necrosis_volume_label.text() == str(round(report["necrosis_preop_volume"], 3)) + ' ml'
    # The numbers only, the units are checked in test_surgical_report_units
    assert report_widget.brain_volume_change_label.text().split(' ')[0] == str(round(report["brain_volume_change"], 2))
    assert report_widget.tumor_to_brain_ratio_preop_label.text().split(' ')[0] == str(round(report["tumor_to_brain_ratio_preop"], 2))
    assert report_widget.tumor_to_brain_ratio_postop_label.text().split(' ')[0] == str(round(report["tumor_to_brain_ratio_postop"], 2))

    # Null in the report: the placeholders stay
    assert report["necrosis_postop_volume"] is None
    assert report_widget.postoperative_necrosis_volume_label.text() == " - ml"
    assert report["flairchanges_preop_volume"] is None
    assert report_widget.preoperative_flairchanges_volume_label.text() == " - ml"
    assert report_widget.postoperative_flairchanges_volume_label.text() == " - ml"
    assert report_widget.necrosis_volume_change_label.text() == " - %"

    qtbot.mouseClick(results_widget.save_patient_pushbutton, Qt.MouseButton.LeftButton)


@pytest.mark.xfail(reason="GUI bug, see night_work report", strict=False)
def test_surgical_report_units(qtbot, test_location, test_data_folder, window):
    """
    The brain volume change and the tumor-brain ratios are percentages (placeholders " - %"), shown with ' ml'.
    """
    qtbot.addWidget(window)
    load_longitudinal_case(qtbot=qtbot, window=window, test_location=test_location, test_data_folder=test_data_folder)
    results_widget = window.single_patient_widget.results_panel.get_patient_results_widget_by_index(0)
    results_widget.results_selector_combobox.setCurrentIndex(results_widget.results_selector_combobox.findText("Surgical"))
    report_widget = results_widget.results_display_stackedwidget.currentWidget()
    units = [report_widget.brain_volume_change_label.text().split(' ')[-1],
             report_widget.tumor_to_brain_ratio_preop_label.text().split(' ')[-1],
             report_widget.tumor_to_brain_ratio_postop_label.text().split(' ')[-1]]
    qtbot.mouseClick(results_widget.save_patient_pushbutton, Qt.MouseButton.LeftButton)
    assert units == ['%', '%', '%']


def test_clinical_reports_per_timestamp(qtbot, test_location, test_data_folder, window):
    """
    The T0 and T1 clinical reports show in the results panel, one entry per structure and timestamp (T0: Tumor,
    T1: Tumor and TumorCE), with the volumes of their JSON. T2 has no report.
    """
    qtbot.addWidget(window)
    patient_folder = load_longitudinal_case(qtbot=qtbot, window=window, test_location=test_location, test_data_folder=test_data_folder)
    results_widget = window.single_patient_widget.results_panel.get_patient_results_widget_by_index(0)
    entries = []
    for i in range(results_widget.results_selector_combobox.count()):
        entries.append(results_widget.results_selector_combobox.itemText(i))
    assert sorted(entries) == sorted(["Features: Tumor - T0", "Surgical", "Features: Tumor - T1", "Features: TumorCE - T1"])
    assert results_widget.results_display_stackedwidget.count() == 4

    for ts in ["T0", "T1"]:
        with open(file=os.path.join(patient_folder, ts, "neuro_clinical_report.json"), mode='r') as infile:
            report = json.load(fp=infile)
        for s in report.keys():
            index = results_widget.results_selector_combobox.findText(f"Features: {s} - {ts}")
            assert index != -1
            results_widget.results_selector_combobox.setCurrentIndex(index)
            report_widget = results_widget.results_display_stackedwidget.currentWidget()
            assert report_widget.structure_name == s
            report_structure = SoftwareConfigResources.getInstance().get_active_patient().get_reporting(uid=report_widget.report_uid)
            assert report_structure.timestamp_uid == ts
            assert report_widget.original_space_volume_label.text() == str(round(report[s]["Patient"]["Volume (ml)"], 2)) + ' ml'
            assert report_widget.mni_space_volume_label.text() == str(round(report[s]["MNI"]["Volume (ml)"], 2)) + ' ml'
    assert results_widget.results_selector_combobox.findText("Features: Tumor - T2") == -1

    qtbot.mouseClick(results_widget.save_patient_pushbutton, Qt.MouseButton.LeftButton)


def test_manual_annotation_class_change_and_reload(qtbot, test_location, test_data_folder, window):
    """
    The manual labels are all imported as Tumor. Their class is changed through the Class combobox of their layer
    widget (T0: TCE to TumorCE, NEC to Necrosis, SNFH to Edema, FLAIRC to FLAIRChanges, T1: Cavity to Cavity), saved,
    the patient is closed and imported again: the classes are in the scene file and in the layer widgets.
    """
    qtbot.addWidget(window)
    patient_folder = load_longitudinal_case(qtbot=qtbot, window=window, test_location=test_location, test_data_folder=test_data_folder)
    scene_filename = os.path.join(patient_folder, "raw-longitudinal-case_scene.raidionics")
    new_classes = {"1647_input-000-t1gd_label_TCE": "TumorCE", "9120_input-000-t1gd_label_NEC": "Necrosis",
                   "1526_input-000-t1gd_label_SNFH": "Edema", "6590_input-000-t1gd_label_FLAIRC": "FLAIRChanges",
                   "556_input-100-t1gd_label_Cavity": "Cavity"}
    patient_uid = SoftwareConfigResources.getInstance().get_active_patient_uid()
    for a in new_classes.keys():
        annotation = SoftwareConfigResources.getInstance().get_active_patient().get_annotation_by_uid(annotation_uid=a)
        assert annotation.get_annotation_class_name() == "Tumor"
        assert annotation.get_generation_type_str() == "Manual"

    for a in new_classes.keys():
        annotation = SoftwareConfigResources.getInstance().get_active_patient().get_annotation_by_uid(annotation_uid=a)
        timestamp_widget = display_mri(qtbot=qtbot, window=window, timestamp_name=annotation.timestamp_uid, mri_uid=annotation.get_parent_mri_uid())
        layer_widget = timestamp_widget.annotations_collapsiblegroupbox.get_layer_widget_by_visible_name(name=a)
        assert layer_widget.annotation_type_combobox.currentText() == "Tumor"
        layer_widget.annotation_type_combobox.setCurrentIndex(layer_widget.annotation_type_combobox.findText(new_classes[a]))
        assert annotation.get_annotation_class_name() == new_classes[a]
    assert SoftwareConfigResources.getInstance().get_active_patient().has_unsaved_changes()

    results_widget = window.single_patient_widget.results_panel.get_patient_results_widget_by_index(0)
    qtbot.mouseClick(results_widget.save_patient_pushbutton, Qt.MouseButton.LeftButton)
    assert not SoftwareConfigResources.getInstance().get_active_patient().has_unsaved_changes()
    with open(file=scene_filename, mode='r') as infile:
        scene = json.load(fp=infile)
    for a in new_classes.keys():
        assert scene["Annotations"][a]["annotation_class"] == new_classes[a]
    assert scene["Annotations"]["7751_input-000-t1gd_label_TC"]["annotation_class"] == "Tumor"

    """Closing the patient (saved, no dialog) and importing it again"""
    qtbot.mouseClick(results_widget.close_patient_pushbutton, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: patient_uid not in SoftwareConfigResources.getInstance().patients_parameters.keys(), timeout=10000)
    import_scene(qtbot=qtbot, window=window, scene_filename=scene_filename)
    patient = SoftwareConfigResources.getInstance().get_active_patient()
    assert len(patient.get_all_annotation_volumes_uids()) == 24
    for a in new_classes.keys():
        annotation = patient.get_annotation_by_uid(annotation_uid=a)
        assert annotation.get_annotation_class_name() == new_classes[a]
        timestamp_widget = display_mri(qtbot=qtbot, window=window, timestamp_name=annotation.timestamp_uid, mri_uid=annotation.get_parent_mri_uid())
        layer_widget = timestamp_widget.annotations_collapsiblegroupbox.get_layer_widget_by_visible_name(name=a)
        assert layer_widget.annotation_type_combobox.currentText() == new_classes[a]
    assert not patient.has_unsaved_changes()

    qtbot.mouseClick(window.single_patient_widget.results_panel.get_patient_results_widget_by_index(0).save_patient_pushbutton, Qt.MouseButton.LeftButton)


def test_empty_labels_display(qtbot, test_location, test_data_folder, window, caplog):
    """
    The TC, TCE and NEC labels of T1 (visit-100) and T2 (visit-101) are all zero: they are imported, listed, and can be
    displayed and hidden without error.
    """
    qtbot.addWidget(window)
    caplog.set_level(level=logging.WARNING)
    load_longitudinal_case(qtbot=qtbot, window=window, test_location=test_location, test_data_folder=test_data_folder)
    empty_labels = ["8533_input-100-t1gd_label_TC", "8175_input-100-t1gd_label_TCE", "1944_input-100-t1gd_label_NEC",
                    "3397_input-101-t1gd_label_TC", "1651_input-101-t1gd_label_TCE", "7830_input-101-t1gd_label_NEC"]
    display_area = window.single_patient_widget.center_panel.display_area_widget
    for a in empty_labels:
        annotation = SoftwareConfigResources.getInstance().get_active_patient().get_annotation_by_uid(annotation_uid=a)
        timestamp_widget = display_mri(qtbot=qtbot, window=window, timestamp_name=annotation.timestamp_uid, mri_uid=annotation.get_parent_mri_uid())
        layer_widget = timestamp_widget.annotations_collapsiblegroupbox.get_layer_widget_by_visible_name(name=a)
        assert annotation.display_volume.max() == 0

        with qtbot.waitSignal(window.single_patient_widget.layers_panel.annotation_view_toggled, timeout=5000) as blocker:
            qtbot.mouseClick(layer_widget.display_toggle_button, Qt.MouseButton.LeftButton)
        assert blocker.args == [a, True]
        assert a in display_area.overlaid_volumes.keys()
        assert display_area.overlaid_volumes[a].max() == 0
        with qtbot.waitSignal(window.single_patient_widget.layers_panel.annotation_view_toggled, timeout=5000) as blocker:
            qtbot.mouseClick(layer_widget.display_toggle_button, Qt.MouseButton.LeftButton)
        assert blocker.args == [a, False]
        assert a not in display_area.overlaid_volumes.keys()

    errors = []
    for r in caplog.records:
        if r.levelno >= logging.ERROR:
            errors.append(r.getMessage())
    assert errors == []
    qtbot.mouseClick(window.single_patient_widget.results_panel.get_patient_results_widget_by_index(0).save_patient_pushbutton, Qt.MouseButton.LeftButton)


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
