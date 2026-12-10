import os
import shutil
from time import sleep

import pytest
from PySide6.QtCore import Qt, QTimer, QPoint
from PySide6.QtWidgets import QApplication, QDialogButtonBox

from utils.software_config import SoftwareConfigResources
from utils.data_structures.UserPreferencesStructure import UserPreferencesStructure

def_loc = UserPreferencesStructure.getInstance().user_home_location


""" Zoom with a right button drag in the 2D views, centred on the press point: the image position under the press point
stays under it while zooming in and out (as long as the image is larger than the view, a smaller image stays centred).
patient0 of the ApprovedExample samples is copied into the patients folder of the test location and loaded through
Import patient > Raidionics, as in test_sp_results_display.py.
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


def drag_zoom(qtbot, viewer, press_point: QPoint, steps: int, zoom_in: bool) -> None:
    """
    Right button drag from press_point, one zoom step per mouse move (downwards zooms in, upwards zooms out).
    """
    qtbot.mousePress(viewer.viewport(), Qt.MouseButton.RightButton, pos=press_point)
    for i in range(steps):
        if zoom_in:
            move_point = QPoint(press_point.x(), press_point.y() + i + 1)
        else:
            move_point = QPoint(press_point.x(), press_point.y() - i - 1)
        qtbot.mouseMove(viewer.viewport(), pos=move_point)
    qtbot.mouseRelease(viewer.viewport(), Qt.MouseButton.RightButton, pos=move_point)


def check_anchor(viewer, press_point: QPoint, image_point) -> None:
    """
    The image position stored at the first press is under press_point, within one screen pixel.
    """
    expected_scene_point = viewer.map_transform.map(image_point)
    scene_point = viewer.mapToScene(press_point)
    assert abs(expected_scene_point.x() - scene_point.x()) <= 1.0
    assert abs(expected_scene_point.y() - scene_point.y()) <= 1.0


def test_zoom_centred_on_press_point(qtbot, test_location, test_data_folder, window):
    """
    Zooming in then out in the axial view, then zooming in the sagittal view: the image position under the press point
    does not move.
    """
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)
    load_saved_patient(qtbot=qtbot, window=window, test_location=test_location, test_data_folder=test_data_folder, patient_folder_name="patient0")
    display_area = window.single_patient_widget.center_panel.display_area_widget
    qtbot.waitUntil(lambda: display_area.axial_viewer.display_2d is not None, timeout=30000)

    """1. Axial view, zooming in then out"""
    viewer = display_area.axial_viewer
    assert viewer.zoom_ratio == 1.0
    press_point = QPoint(int(viewer.viewport().width() / 2) - 25, int(viewer.viewport().height() / 2) + 20)
    image_point = viewer.inverse_map_transform.map(viewer.mapToScene(press_point))
    drag_zoom(qtbot=qtbot, viewer=viewer, press_point=press_point, steps=60, zoom_in=True)
    assert viewer.zoom_ratio == pytest.approx(2.5)
    # The image is larger than the view, so the scroll bars can bring the press point back
    assert viewer.horizontalScrollBar().maximum() > 0
    assert viewer.verticalScrollBar().maximum() > 0
    check_anchor(viewer=viewer, press_point=press_point, image_point=image_point)

    image_point = viewer.inverse_map_transform.map(viewer.mapToScene(press_point))
    drag_zoom(qtbot=qtbot, viewer=viewer, press_point=press_point, steps=20, zoom_in=False)
    assert viewer.zoom_ratio == pytest.approx(2.0)
    check_anchor(viewer=viewer, press_point=press_point, image_point=image_point)

    """2. Sagittal view, zooming in"""
    viewer = display_area.sagittal_viewer
    press_point = QPoint(int(viewer.viewport().width() / 2) + 30, int(viewer.viewport().height() / 2) - 15)
    image_point = viewer.inverse_map_transform.map(viewer.mapToScene(press_point))
    drag_zoom(qtbot=qtbot, viewer=viewer, press_point=press_point, steps=60, zoom_in=True)
    assert viewer.zoom_ratio == pytest.approx(2.5)
    assert viewer.horizontalScrollBar().maximum() > 0
    check_anchor(viewer=viewer, press_point=press_point, image_point=image_point)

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
