from pathlib import PurePosixPath

from django.core.files.storage import FileSystemStorage
from django.urls import reverse
from django.utils.deconstruct import deconstructible


GRC_STUDENT_ATTACHMENT_PREFIX = 'grc_student_pdfs/'


@deconstructible
class CourseAttachmentStorage(FileSystemStorage):
    def url(self, name):
        if name.startswith(GRC_STUDENT_ATTACHMENT_PREFIX):
            course_id = int(PurePosixPath(name).parent.name)
            return reverse('grc_student_pdf', args=[course_id])
        return super().url(name)

    def path(self, name):
        if name.startswith(GRC_STUDENT_ATTACHMENT_PREFIX):
            from .grc_answer_keys import student_path

            return str(student_path(int(PurePosixPath(name).stem)))
        return super().path(name)

    def delete(self, name):
        # Replacing a reference must never delete a file from the approved bundle.
        if not name.startswith(GRC_STUDENT_ATTACHMENT_PREFIX):
            super().delete(name)
