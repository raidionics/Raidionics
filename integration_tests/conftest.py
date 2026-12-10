import os
import shutil
import requests
import zipfile

import pytest

from gui.RaidionicsMainWindow import RaidionicsMainWindow
from utils.software_config import SoftwareConfigResources
from utils.data_structures.UserPreferencesStructure import UserPreferencesStructure

# Creating the singleton (and its session log file handler) before any window, as main.py does. Otherwise the
# LogReaderThread started by the first window can read the singleton half-initialized (session log filename None).
_ = SoftwareConfigResources.getInstance().get_session_log_filename()

# On a display, Chromium GPU rendering of a QWebEngineView (contrast dialog histogram) can freeze the GUI thread when
# OpenGL is not available to Qt ("Failed to create RHI for backend: OpenGL"), the dialog then never closes.
if "QTWEBENGINE_CHROMIUM_FLAGS" not in os.environ.keys():
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = "--disable-gpu"


@pytest.fixture
def test_location(request):
    """
    The integrationtests folder next to the test file is the user home for the test. Only the saved patients and
    studies are removed, the test data folders are kept from one test to the next.
    """
    test_loc = os.path.join(os.path.dirname(os.path.realpath(request.module.__file__)), 'integrationtests')
    UserPreferencesStructure.getInstance().user_home_location = test_loc
    os.makedirs(test_loc, exist_ok=True)
    if os.path.exists(os.path.join(test_loc, "patients")):
        shutil.rmtree(os.path.join(test_loc, "patients"))
    if os.path.exists(os.path.join(test_loc, "studies")):
        shutil.rmtree(os.path.join(test_loc, "studies"))
    return test_loc


@pytest.fixture
def test_data_folder(request):
    """
    Copied from the RAIDIONICS_TEST_SAMPLES folder when the variable is set, downloaded otherwise (as on CI).
    """
    test_data_url = 'https://github.com/raidionics/Raidionics-models/releases/download/v1.3.0-rc/Samples-Raidionics-ApprovedExample-v1.3.1.zip'
    test_dir = os.path.join(os.path.dirname(os.path.realpath(request.module.__file__)), 'integrationtests')
    test_data_dir = os.path.join(test_dir, 'ApprovedExample')
    if os.path.exists(test_data_dir) and len(os.listdir(test_data_dir)) > 0:
        return test_data_dir

    samples_folder = os.environ["RAIDIONICS_TEST_SAMPLES"] if "RAIDIONICS_TEST_SAMPLES" in os.environ.keys() else None
    if samples_folder is not None:
        shutil.copytree(src=os.path.join(samples_folder, 'ApprovedExample'), dst=test_data_dir, dirs_exist_ok=True)
        return test_data_dir

    archive_dl_dest = os.path.join(test_dir, 'raidionics_resources.zip')
    headers = {}
    response = requests.get(test_data_url, headers=headers, stream=True)
    response.raise_for_status()
    if response.status_code == requests.codes.ok:
        with open(archive_dl_dest, "wb") as f:
            for chunk in response.iter_content(chunk_size=1048576):
                f.write(chunk)
    with zipfile.ZipFile(archive_dl_dest, 'r') as zip_ref:
        zip_ref.extractall(test_dir)
    return test_data_dir


@pytest.fixture
def dicom_resources_folder(request):
    """
    Copied from the RAIDIONICS_TEST_SAMPLES folder when the variable is set, downloaded otherwise (as on CI).
    """
    test_data_url = 'https://github.com/raidionics/Raidionics-models/releases/download/v1.3.0-rc/Samples-Raidionics-IntegrationTestDicom-v1.3.1.zip'
    test_dir = os.path.join(os.path.dirname(os.path.realpath(request.module.__file__)), 'integrationtests')
    dicom_resources_dir = os.path.join(test_dir, 'IntegrationTest-dicom')
    if os.path.exists(dicom_resources_dir) and len(os.listdir(dicom_resources_dir)) > 0:
        return dicom_resources_dir

    samples_folder = os.environ["RAIDIONICS_TEST_SAMPLES"] if "RAIDIONICS_TEST_SAMPLES" in os.environ.keys() else None
    if samples_folder is not None:
        shutil.copytree(src=os.path.join(samples_folder, 'IntegrationTest-dicom'), dst=dicom_resources_dir, dirs_exist_ok=True)
        return dicom_resources_dir

    archive_dl_dest = os.path.join(test_dir, 'raidionics_dicom_resources.zip')
    headers = {}
    response = requests.get(test_data_url, headers=headers, stream=True)
    response.raise_for_status()
    if response.status_code == requests.codes.ok:
        with open(archive_dl_dest, "wb") as f:
            for chunk in response.iter_content(chunk_size=1048576):
                f.write(chunk)
    with zipfile.ZipFile(archive_dl_dest, 'r') as zip_ref:
        zip_ref.extractall(test_dir)
    return dicom_resources_dir


@pytest.fixture
def window():
    """

    """
    window = RaidionicsMainWindow()
    window.on_clear_scene()
    UserPreferencesStructure.getInstance().disable_modal_warnings = True
    # return window
    yield window
    # Every test builds its own window, its log reader must stop or they pile up over a run
    if window.logs_thread.isRunning():
        window.logs_thread.stop()
