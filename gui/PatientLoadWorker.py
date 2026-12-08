from PySide6.QtCore import QThread, Signal
from utils.software_config import SoftwareConfigResources

# Module-level registry: keeps workers alive until run() exits, preventing Python GC
# from destroying the QThread while the OS thread is still running.
_active_workers = []


class PatientLoadWorker(QThread):
    """
    Offloads the release-from-memory + load-in-memory operations to a background thread so that
    patient switching does not block the GUI event loop.
    """
    finished = Signal(str)  # emits patient_uid once arrays are ready

    def __init__(self, patient_uid: str, parent=None):
        super().__init__(parent)
        self._patient_uid = patient_uid
        _active_workers.append(self)

    def run(self):
        try:
            SoftwareConfigResources.getInstance().set_active_patient(self._patient_uid)
            self.finished.emit(self._patient_uid)
        finally:
            _active_workers.remove(self)