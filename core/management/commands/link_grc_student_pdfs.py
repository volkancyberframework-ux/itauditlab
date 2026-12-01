from hashlib import file_digest

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from core.course_attachment_storage import GRC_STUDENT_ATTACHMENT_PREFIX
from core.grc_answer_keys import PROGRAM_SLUG, STUDENT_ASSETS, student_path
from core.models import Course, LearningProgramStep


class Command(BaseCommand):
    help = 'Link the verified GRC student PDF bundle to empty course attachment fields.'

    def handle(self, *args, **options):
        expected = {int(number) for number in STUDENT_ASSETS}
        steps = list(LearningProgramStep.objects.filter(
            program__slug=PROGRAM_SLUG, order__in=expected,
        ).order_by('order'))
        if {step.order for step in steps} != expected or len({step.course_id for step in steps}) != len(expected):
            raise CommandError('The program must have a distinct course for each PDF in the manifest.')

        for step in steps:
            asset = student_path(step.order)
            entry = STUDENT_ASSETS[str(step.order)]
            if not asset.is_file() or asset.stat().st_size != entry['bytes']:
                raise CommandError(f'Lesson {step.order} student PDF is missing or has the wrong size.')
            with asset.open('rb') as source:
                if file_digest(source, 'sha256').hexdigest() != entry['sha256']:
                    raise CommandError(f'Lesson {step.order} student PDF does not match the manifest.')

        with transaction.atomic():
            courses = Course.objects.select_for_update().order_by('pk').in_bulk(
                [step.course_id for step in steps],
            )
            updated = []
            for step in steps:
                course = courses[step.course_id]
                if not (course.attachment.name or '').strip():
                    course.attachment = f'{GRC_STUDENT_ATTACHMENT_PREFIX}{course.pk}/{step.order}.pdf'
                    updated.append(course)
            Course.objects.bulk_update(updated, ['attachment'])

        self.stdout.write(self.style.SUCCESS(
            f'Verified {len(steps)} student PDFs. Linked {len(updated)} course attachments. '
            f'Preserved {len(steps) - len(updated)} existing attachments.'
        ))
