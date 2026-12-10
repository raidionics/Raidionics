import traceback
import shutil
from aenum import Enum, unique
import logging
from typing import Union, Any, Tuple, List
import numpy as np
import nibabel as nib
from nibabel.processing import resample_to_output
from copy import deepcopy
import os
from pathlib import PurePath
import re

from utils.utilities import get_type_from_string, get_type_from_name, input_file_type_conversion
from utils.data_structures.UserPreferencesStructure import UserPreferencesStructure

@unique
class AnnotationClassType(Enum):
    """
    Specification regarding the content of the annotation.
    Values in [0, 99] will cover neurological targets, in [100, 199] thoracic targets, for now.
    """
    _init_ = 'value string'

    Brain = 0, 'Brain'
    Tumor = 1, 'Tumor'  # Corresponds to the tumor core
    Necrosis = 2, 'Necrosis'
    FLAIRChanges = 3, 'FLAIR/T2 Changes'  # Nonenhancing progression
    Cavity = 4, 'Cavity'
    TumorCE = 5, 'Contrast-Enhancing Tumor'
    WT = 6, 'Whole Tumor'  # Corresponds to the sum of the tumor-CE, necrosis, and edema
    Edema = 7, 'Surrounding non-enhancing FLAIR changes'
    # @TODO. Is FLAIRChanges the whole tumor and should we support an edema category in addition?

    Lungs = 100, 'Lungs'
    Airways = 101, 'Airways'

    Other = 999, 'Other'

    def __str__(self):
        return self.string


@unique
class AnnotationGenerationType(Enum):
    """
    Simple specification regarding the generation of the annotation, whether by a human annotater or through the
    automatic segmentation algorithm
    """
    _init_ = 'value string'

    Automatic = 0, 'Automatic'
    Manual = 1, 'Manual'
    Other = 999, 'Other'

    def __str__(self):
        return self.string


class AnnotationVolume:
    """
    Class defining how an annotation volume should be handled.
    """
    # @TODO. If we generate the probability map, could store it here and give the possibility to adjust the
    # cut-off threshold for refinement?
    # @TODO2. Add a toggle boolean, for reloading patient closer to last edited state.

    _unique_id = ""  # Internal unique identifier for the annotation volume
    _raw_input_filepath = ""  # Folder location containing the raw annotation file
    _usable_input_filepath = ""  # Usable volume filepath, e.g., after conversion from nrrd to nifti (or other)
    _output_patient_folder = ""  # Destination folder containing the patient's results
    _timestamp_uid = None  # Internal unique identifier to the investigation timestamp, for saving on disk purposes.
    _timestamp_folder_name = ""  # Folder name for the aforementioned timestamp (based off its display name)
    _annotation_class = AnnotationClassType.Tumor  # Type of annotation
    _resampled_input_volume = None  # np.ndarray with the resampled raw values, expressed in default space
    _resampled_input_volume_filepath = None  # Filepath for storing the aforementioned volume
    _parent_mri_uid = ""  # Internal unique identifier for the MRI volume to which this annotation is linked
    _generation_type = AnnotationGenerationType.Manual  # Generation method for the annotation
    _display_name = ""
    _display_volume = None  # Displayable version of the annotation volume (e.g., resampled isotropically)
    _registered_volume_filepaths = {}  # List of filepaths on disk with the registered volumes
    _registered_volumes = {}  # List of numpy arrays with the registered volumes
    _display_opacity = 50  # Percentage indicating the opacity for blending the annotation with the rest
    _display_color = [255, 255, 255, 255]  # Visible color for the annotation, with format: [r, g, b, a]
    _default_affine = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 0]]  # Affine matrix for dumping resampled files
    _unsaved_changes = False  # Documenting any change, for suggesting saving when swapping between patients

    def __init__(self, uid: str, input_filename: str, output_patient_folder: str, inv_ts_uid: str,
                 parent_mri_uid: str, inv_ts_folder_name: str = None, reload_params: {} = None) -> None:
        try:
            self.__reset()
            self._unique_id = uid
            self._raw_input_filepath = input_filename
            self._output_patient_folder = output_patient_folder
            self._timestamp_uid = inv_ts_uid
            if inv_ts_folder_name:
                self._timestamp_folder_name = inv_ts_folder_name
            else:
                self._timestamp_folder_name = re.sub(' +', '_', self._timestamp_uid.strip())
            self._display_name = uid
            self._parent_mri_uid = parent_mri_uid

            if reload_params:
                self.__reload_from_disk(reload_params)
            else:
                self.__init_from_scratch()
        except Exception as e:
            raise RuntimeError(e)

    def __reset(self):
        """
        All objects share class or static variables.
        An instance or non-static variables are different for different objects (every object has a copy).
        """
        self._unique_id = ""
        self._raw_input_filepath = ""
        self._usable_input_filepath = ""
        self._output_patient_folder = ""
        self._timestamp_uid = None
        self._timestamp_folder_name = ""
        self._annotation_class = AnnotationClassType.Tumor
        self._resampled_input_volume = None
        self._resampled_input_volume_filepath = None
        self._parent_mri_uid = ""
        self._generation_type = AnnotationGenerationType.Manual
        self._display_name = ""
        self._display_volume = None
        self._registered_volume_filepaths = {}
        self._registered_volumes = {}
        self._display_opacity = 50
        self._display_color = [255, 255, 255, 255]
        self._default_affine = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 0]]
        self._unsaved_changes = False

    @property
    def unique_id(self) -> str:
        return self._unique_id

    def load_in_memory(self) -> None:
        try:
            if self._resampled_input_volume_filepath and os.path.exists(self._resampled_input_volume_filepath):
                self._resampled_input_volume = nib.load(self._resampled_input_volume_filepath).get_fdata()[:]
            else:
                self.__generate_standardized_input_volume()
            self.__generate_display_volume()
        except Exception as e:
            raise ValueError("[AnnotationStructure] Loading in memory failed with: {}".format(e))

    def release_from_memory(self) -> None:
        self._display_volume = None
        self._resampled_input_volume = None
        self.registered_volumes = {}

    def delete(self) -> None:
        try:
            if self._resampled_input_volume_filepath and os.path.exists(self._resampled_input_volume_filepath):
                os.remove(self._resampled_input_volume_filepath)

            # In case the annotation was automatically generated, its raw version lies inside the patient folder,
            # and can be safely erased
            if self._raw_input_filepath and self.output_patient_folder in self._raw_input_filepath\
                    and os.path.exists(self._raw_input_filepath):
                os.remove(self._raw_input_filepath)
            if self.usable_input_filepath and self.output_patient_folder in self.usable_input_filepath\
                    and os.path.exists(self.usable_input_filepath):
                os.remove(self.usable_input_filepath)

            if self.registered_volume_filepaths and len(self.registered_volume_filepaths.keys()) > 0:
                for k in list(self.registered_volume_filepaths.keys()):
                    os.remove(self.registered_volume_filepaths[k])
        except Exception as e:
            raise RuntimeError("Annotation structure deletion failed with: {}".format(e))

    def set_unsaved_changes_state(self, state: bool) -> None:
        self._unsaved_changes = state

    def has_unsaved_changes(self) -> bool:
        return self._unsaved_changes

    def get_annotation_class_enum(self) -> Enum:
        return self._annotation_class

    def get_annotation_class_str(self) -> str:
        return str(self._annotation_class)

    def get_annotation_class_name(self) -> str:
        return self._annotation_class.name

    def set_annotation_class_type(self, anno_type: Union[str, Enum], manual: bool = True) -> None:
        """
        Update the annotation class type.

        Parameters
        ----------
        anno_type: str, AnnotationClassType
            New annotation class type to associate with the current Annotation, either a str or AnnotationClassType.
        manual: bool
            To specify if the change warrants a change of the saved state. True for calls coming from a user input and
            False for internal calls linked to loading/reloading of the instance.
        """
        if isinstance(anno_type, str):
            ctype = get_type_from_name(AnnotationClassType, anno_type)
            if ctype != -1:
                self._annotation_class = ctype
        elif isinstance(anno_type, AnnotationClassType):
            self._annotation_class = anno_type

        if manual:
            logging.debug("Unsaved changes - Annotation volume class changed to {}.".format(str(self._annotation_class)))
            self._unsaved_changes = True

    @property
    def raw_input_filepath(self) -> str:
        return self._raw_input_filepath

    @property
    def usable_input_filepath(self) -> str:
        return self._usable_input_filepath

    @usable_input_filepath.setter
    def usable_input_filepath(self, filepath: str) -> None:
        self._usable_input_filepath = filepath

    @property
    def registered_volume_filepaths(self) -> dict:
        return self._registered_volume_filepaths

    @registered_volume_filepaths.setter
    def registered_volume_filepaths(self, new_filepaths: dict) -> None:
        self._registered_volume_filepaths = new_filepaths

    @property
    def registered_volumes(self) -> dict:
        return self._registered_volumes

    @registered_volumes.setter
    def registered_volumes(self, new_volumes: dict) -> None:
        self._registered_volumes = new_volumes

    @property
    def display_name(self) -> str:
        return self._display_name

    @display_name.setter
    def display_name(self, name: str) -> None:
        self._display_name = name
        self._unsaved_changes = True
        logging.debug("Unsaved changes - Annotation volume display name changed to {}.".format(name))

    @property
    def output_patient_folder(self) -> str:
        return self._output_patient_folder

    @output_patient_folder.setter
    def output_patient_folder(self, output_folder: str) -> None:
        try:
            if self._raw_input_filepath and self._output_patient_folder in self._raw_input_filepath:
                self._raw_input_filepath = self._raw_input_filepath.replace(self._output_patient_folder, output_folder)
            if self.usable_input_filepath and self._output_patient_folder in self.usable_input_filepath:
                self.usable_input_filepath = self.usable_input_filepath.replace(self._output_patient_folder,
                                                                                  output_folder)
            if self._resampled_input_volume_filepath:
                self._resampled_input_volume_filepath = self._resampled_input_volume_filepath.replace(
                    self._output_patient_folder, output_folder)

            for i, fn in enumerate(self.registered_volume_filepaths.keys()):
                self.registered_volume_filepaths[fn] = self.registered_volume_filepaths[fn].replace(self._output_patient_folder, output_folder)

            self._output_patient_folder = output_folder
        except Exception as e:
            raise ValueError("Changing the output patient folder name for the AnnotationStructure failed with: {}".format(e))

    @property
    def timestamp_uid(self) -> str:
        return self._timestamp_uid

    @property
    def timestamp_folder_name(self) -> str:
        return self._timestamp_folder_name

    @timestamp_folder_name.setter
    def timestamp_folder_name(self, folder_name: str) -> None:
        try:
            for i, fn in enumerate(self.registered_volume_filepaths.keys()):
                self.registered_volume_filepaths[fn] = self.registered_volume_filepaths[fn].replace(self._timestamp_folder_name, folder_name)
            self._timestamp_folder_name = folder_name
            if self.output_patient_folder in self._raw_input_filepath:
                if os.name == 'nt':
                    path_parts = list(PurePath(os.path.relpath(self._raw_input_filepath,
                                                               self.output_patient_folder)).parts[1:])
                    rel_path = PurePath()
                    rel_path = rel_path.joinpath(self.output_patient_folder)
                    rel_path = rel_path.joinpath(self._timestamp_folder_name)
                    for x in path_parts:
                        rel_path = rel_path.joinpath(x)
                    self._raw_input_filepath = os.fspath(rel_path)
                else:
                    rel_path = '/'.join(os.path.relpath(self._raw_input_filepath,
                                                        self.output_patient_folder).split('/')[1:])
                    self._raw_input_filepath = os.path.join(self.output_patient_folder, self._timestamp_folder_name,
                                                            rel_path)
            if self.output_patient_folder in self.usable_input_filepath:
                if os.name == 'nt':
                    path_parts = list(PurePath(os.path.relpath(self.usable_input_filepath,
                                                               self.output_patient_folder)).parts[1:])
                    rel_path = PurePath()
                    rel_path = rel_path.joinpath(self.output_patient_folder)
                    rel_path = rel_path.joinpath(self._timestamp_folder_name)
                    for x in path_parts:
                        rel_path = rel_path.joinpath(x)
                    self.usable_input_filepath = os.fspath(rel_path)
                else:
                    rel_path = '/'.join(os.path.relpath(self.usable_input_filepath,
                                                        self.output_patient_folder).split('/')[1:])
                    self.usable_input_filepath = os.path.join(self.output_patient_folder, self._timestamp_folder_name,
                                                               rel_path)
            if self._resampled_input_volume_filepath and \
                    self.output_patient_folder in self._resampled_input_volume_filepath:
                if os.name == 'nt':
                    path_parts = list(PurePath(os.path.relpath(self._resampled_input_volume_filepath,
                                                               self.output_patient_folder)).parts[1:])
                    rel_path = PurePath()
                    rel_path = rel_path.joinpath(self.output_patient_folder)
                    rel_path = rel_path.joinpath(self._timestamp_folder_name)
                    for x in path_parts:
                        rel_path = rel_path.joinpath(x)
                    self._resampled_input_volume_filepath = os.fspath(rel_path)
                else:
                    rel_path = '/'.join(os.path.relpath(self._resampled_input_volume_filepath,
                                                        self.output_patient_folder).split('/')[1:])
                    self._resampled_input_volume_filepath = os.path.join(self.output_patient_folder,
                                                                         self._timestamp_folder_name, rel_path)
        except Exception as e:
            raise ValueError("Changing the timestamp folder name for the AnnotationStructure failed with: {}".format(e))

    def get_display_opacity(self) -> int:
        return self._display_opacity

    def set_display_opacity(self, opacity: int) -> None:
        self._display_opacity = opacity
        self._unsaved_changes = True
        logging.debug("Unsaved changes - Annotation volume opacity edited.")

    @property
    def display_color(self) -> List[int]:
        return self._display_color

    @display_color.setter
    def display_color(self, value: List[int]) -> None:
        self._display_color = value
        self._unsaved_changes = True
        logging.debug("Unsaved changes - Annotation volume display color edited.")

    @property
    def display_volume(self) -> np.ndarray:
        return self._display_volume

    # @TODO. Has to be updated to match the @getter @setter pattern.
    def get_parent_mri_uid(self) -> str:
        return self._parent_mri_uid

    def set_parent_mri_uid(self, parent_uid: str) -> None:
        self._parent_mri_uid = parent_uid
        self._unsaved_changes = True
        logging.debug("Unsaved changes - Annotation volume parent MRI uid changed to {}.".format(parent_uid))

    def get_generation_type_enum(self) -> Enum:
        return self._generation_type

    def get_generation_type_str(self) -> str:
        return str(self._generation_type)

    def set_generation_type(self, generation_type: Union[str, Enum], manual: bool = True) -> None:
        """
        Update the EnumType regarding how the annotation has been obtained, from [Manual, Automatic].

        Parameters
        ----------
        generation_type: str, AnnotationGenerationType
            New generation type to associate with the current Annotation, either a str or AnnotationGenerationType.
        manual: bool
            To specify if the change warrants a change of the saved state. True for calls coming from a user input and
            False for internal calls linked to loading/reloading of the instance.
        """
        if isinstance(generation_type, str):
            ctype = get_type_from_string(AnnotationGenerationType, generation_type)
            if ctype != -1:
                self._generation_type = ctype
        elif isinstance(generation_type, AnnotationGenerationType):
            self._generation_type = generation_type

        if manual:
            logging.debug("Unsaved changes - Annotation volume generation type changed to {}.".format(
                str(self._generation_type)))
            self._unsaved_changes = True

    def set_usable_filepath_as_raw(self) -> None:
        """
        @TODO. Should make it so that we also save the dicom metadata in that case.
        In case of DICOM MRI Series loading, the raw input filepath is a temporary conversion as nifti format of
        the raw DICOM content, which is deleted upon creation completion, and as such the filepath should be adjusted.
        The display volume needs also to be created as it is a first time use.
        """
        self._raw_input_filepath = self.usable_input_filepath
        self.__generate_display_volume()

    def save(self) -> dict:
        """

        """
        try:
            # Disk operations
            if not self._resampled_input_volume is None:
                self._resampled_input_volume_filepath = os.path.join(self.output_patient_folder,
                                                                     self._timestamp_folder_name, 'display',
                                                                     self._unique_id + '_resampled.nii.gz')
                if not os.path.exists(self._resampled_input_volume_filepath):
                    nib.save(nib.Nifti1Image(self._resampled_input_volume, affine=self._default_affine),
                             self._resampled_input_volume_filepath)

            # Parameters-filling operations
            volume_params = {}
            base_patient_folder = self.output_patient_folder
            volume_params['display_name'] = self._display_name
            if self.output_patient_folder in self._raw_input_filepath:
                volume_params['raw_input_filepath'] = os.path.relpath(self._raw_input_filepath, base_patient_folder)
            else:
                volume_params['raw_input_filepath'] = self._raw_input_filepath

            if self.output_patient_folder in self.usable_input_filepath:
                volume_params['usable_input_filepath'] = os.path.relpath(self.usable_input_filepath,
                                                                         base_patient_folder)
            else:
                volume_params['usable_input_filepath'] = self.usable_input_filepath

            volume_params['resample_input_filepath'] = os.path.relpath(self._resampled_input_volume_filepath,
                                                                       base_patient_folder)

            if self.registered_volume_filepaths and len(self.registered_volume_filepaths.keys()) != 0:
                reg_volumes = {}
                for k in list(self.registered_volume_filepaths.keys()):
                    reg_volumes[k] = os.path.relpath(self.registered_volume_filepaths[k], base_patient_folder)
                volume_params['registered_volume_filepaths'] = reg_volumes

            volume_params['annotation_class'] = self._annotation_class.name
            volume_params['generation_type'] = str(self._generation_type)
            volume_params['parent_mri_uid'] = self._parent_mri_uid
            volume_params['investigation_timestamp_uid'] = self._timestamp_uid
            volume_params['display_name'] = self._display_name
            volume_params['display_color'] = self._display_color
            volume_params['display_opacity'] = self._display_opacity
            self._unsaved_changes = False
            return volume_params
        except Exception as e:
            raise RuntimeError("AnnotationStructure saving failed with: {}".format(e))

    def import_registered_volume(self, filepath: str, registration_space: str) -> None:
        """
        @TODO. Should not be just the registration space but combo space/timestamp...
        """
        try:
            registered_space_folder = os.path.join(self.output_patient_folder,
                                                   self._timestamp_folder_name, 'raw', registration_space)
            os.makedirs(registered_space_folder, exist_ok=True)
            dest_path = os.path.join(registered_space_folder, os.path.basename(filepath))
            shutil.copyfile(filepath, dest_path)
            self.registered_volume_filepaths[registration_space] = dest_path
            self.registered_volumes[registration_space] = nib.load(dest_path).get_fdata()[:]
            logging.debug("""Unsaved changes - Registered annotation volume to space {} added in {}.""".format(
                registration_space, dest_path))
            self._unsaved_changes = True
        except Exception as e:
            raise RuntimeError("Error while importing a registered annotation volume with: {}".format(e))

    def __init_from_scratch(self) -> None:
        try:
            os.makedirs(self.output_patient_folder, exist_ok=True)
            os.makedirs(os.path.join(self.output_patient_folder, self._timestamp_folder_name), exist_ok=True)
            os.makedirs(os.path.join(self.output_patient_folder, self._timestamp_folder_name, 'raw'), exist_ok=True)
            os.makedirs(os.path.join(self.output_patient_folder, self._timestamp_folder_name, 'display'), exist_ok=True)

            self.usable_input_filepath = input_file_type_conversion(input_filename=self._raw_input_filepath,
                                                                     output_folder=os.path.join(self.output_patient_folder,
                                                                                                self._timestamp_folder_name,
                                                                                                'raw'))
            self.__generate_standardized_input_volume()
            if self.output_patient_folder not in self.raw_input_filepath:
                self.__generate_display_volume()
            self.__parse_annotation_class()
        except Exception as e:
            raise RuntimeError("""Initializing annotation structure from scratch failed  for: {}
            with: {}.""".format(self._raw_input_filepath, e))

    def __parse_annotation_class(self) -> None:
        """
        Guessing the class from the file name, from the part after label/annotation when there is one (e.g.,
        input-000-t1gd_label_TCE.nii.gz). Tumor (core) stays the default. Pipeline results set their class afterwards.
        """
        base_name = os.path.basename(self._raw_input_filepath).split('.')[0].lower()
        label_match = re.search(r'(?:label|annotation)[-_](.+)$', base_name)
        if label_match is not None:
            base_name = label_match.group(1)

        if re.search(r'brain', base_name):
            self._annotation_class = AnnotationClassType.Brain
        elif re.search(r'cavity|resection|(?<![a-z])rc(?![a-z])', base_name):
            self._annotation_class = AnnotationClassType.Cavity
        elif re.search(r'necro|(?<![a-z])(nec|ncr)(?![a-z])', base_name):
            self._annotation_class = AnnotationClassType.Necrosis
        elif re.search(r'tumou?r[-_]?ce|enhanc|(?<![a-z])(tce|et)(?![a-z])', base_name):
            self._annotation_class = AnnotationClassType.TumorCE
        elif re.search(r'edema|oedema|snfh|(?<![a-z])ed(?![a-z])', base_name):
            self._annotation_class = AnnotationClassType.Edema
        elif re.search(r'flair', base_name):
            self._annotation_class = AnnotationClassType.FLAIRChanges
        elif re.search(r'whole|(?<![a-z])wt(?![a-z])', base_name):
            self._annotation_class = AnnotationClassType.WT
        elif re.search(r'lung', base_name):
            self._annotation_class = AnnotationClassType.Lungs
        elif re.search(r'airway', base_name):
            self._annotation_class = AnnotationClassType.Airways
        else:
            self._annotation_class = AnnotationClassType.Tumor

    def __reload_from_disk(self, parameters: dict) -> None:
        """
        Fill all variables in their states when the patient was last saved. In addition, tries to accommodate for
        potentially missing variables without crashing.

        Parameters
        ---------
        parameters: dict
            Dictionary containing all information to reload as saved on disk inside the .raidionics file.
        """
        try:
            if os.path.exists(parameters['raw_input_filepath']):
                self._raw_input_filepath = parameters['raw_input_filepath']
            else:
                self._raw_input_filepath = os.path.join(self.output_patient_folder, parameters['raw_input_filepath'])

            # To check whether the usable filepath has been provided by the user (hence lies somewhere on the machine)
            # or was generated by the software and lies within the patient folder.
            if os.path.exists(parameters['usable_input_filepath']):
                self.usable_input_filepath = parameters['usable_input_filepath']
            else:
                self.usable_input_filepath = os.path.join(self.output_patient_folder, parameters['usable_input_filepath'])

            # The resampled volume can only be inside the output patient folder as it is internally computed and cannot be
            # manually imported into the software.
            self._resampled_input_volume_filepath = os.path.join(self.output_patient_folder,
                                                                 parameters['resample_input_filepath'])
            if os.path.exists(self._resampled_input_volume_filepath):
                self._resampled_input_volume = nib.load(self._resampled_input_volume_filepath).get_fdata()[:]
            else:
                # Patient wasn't saved after loading, hence the volume was not stored on disk and must be recomputed
                self.__generate_standardized_input_volume()

            if 'registered_volume_filepaths' in parameters.keys():
                for k in list(parameters['registered_volume_filepaths'].keys()):
                    self.registered_volume_filepaths[k] = os.path.join(self.output_patient_folder,
                                                                       parameters['registered_volume_filepaths'][k])
                    self.registered_volumes[k] = nib.load(self.registered_volume_filepaths[k]).get_fdata()[:]

            self.set_annotation_class_type(anno_type=parameters['annotation_class'], manual=False)
            self.set_generation_type(generation_type=parameters['generation_type'], manual=False)
            self._parent_mri_uid = parameters['parent_mri_uid']
            self._timestamp_uid = parameters['investigation_timestamp_uid']
            self._timestamp_folder_name = parameters['resample_input_filepath'].split('/')[0]
            if os.name == 'nt':
                self._timestamp_folder_name = list(PurePath(parameters['resample_input_filepath']).parts)[0]
            self._display_name = parameters['display_name']
            self._display_color = parameters['display_color']
            self._display_opacity = parameters['display_opacity']
        except Exception as e:
            raise RuntimeError("""Reloading annotation structure from disk failed for: {} 
            with: {}.""".format(self.display_name, e))

    def __generate_standardized_input_volume(self) -> None:
        """
        In order to make sure the annotation volume will be displayed correctly across the three views, a
        standardization is necessary to set the volume orientation to a common standard.
        """
        try:
            if not self.usable_input_filepath or not os.path.exists(self.usable_input_filepath):
                raise NameError("Usable input filepath does not exist on disk with value: {}".format(
                    self.usable_input_filepath))

            image_nib = nib.load(self.usable_input_filepath)
            resampled_input_ni = resample_to_output(image_nib, order=0)
            self._resampled_input_volume = resampled_input_ni.get_fdata()[:].astype('uint8')
        except Exception as e:
            raise RuntimeError("Input volume standardization failed with: {}".format(e))

    def __generate_display_volume(self) -> None:
        """
        Generate a display-compatible copy of the annotation volume, either in raw patient space or any atlas space.
        If the viewing should be performed in a desired reference space, but no annotation has been generated for it,
        the default annotation in patient space will be shown.

        A display copy of the annotation volume is set up, allowing for on-the-fly modifications.

        @TODO. Check if more than one label in the file?
        @TODO. Warning is triggered for a double registered annotation (FLAIR > T1 > MNI)...
        """
        base_volume = self._resampled_input_volume

        if UserPreferencesStructure.getInstance().display_space != 'Patient' and\
            UserPreferencesStructure.getInstance().display_space in self.registered_volumes.keys():
            base_volume = self.registered_volumes[UserPreferencesStructure.getInstance().display_space]
        self._display_volume = deepcopy(base_volume)

        if UserPreferencesStructure.getInstance().display_space != 'Patient' and \
                UserPreferencesStructure.getInstance().display_space not in self.registered_volumes.keys():
            logging.warning(""" [Software warning] The selected annotation ({}) does not have any expression in {} space. The default annotation in patient space is therefore used.""".format(self.get_annotation_class_str(),
                       UserPreferencesStructure.getInstance().display_space))