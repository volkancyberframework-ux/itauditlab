from zipfile import BadZipFile

from django import forms
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import redirect, render
from django.urls import path, reverse
from django.utils import timezone

from .grc_answer_keys import ASSETS, DESCRIPTION, PROGRAM_SLUG, import_bundle, key_path, student_path
from .models import CustomUser, GRCAnswerKeyAccess, LearningProgramStep


class VerificationForm(forms.ModelForm):
    confirm_violation = forms.BooleanField(
        label='Kanıtı inceledim, teslimden önce açma ihlali doğrulandı ve hesap askıya alınacak.',
        required=False,
    )

    class Meta:
        model = GRCAnswerKeyAccess
        fields = ('submitted_at', 'violation_note')

    def clean_submitted_at(self):
        value = self.cleaned_data['submitted_at']
        if value and value > timezone.now():
            raise forms.ValidationError('Doğrulanan gönderim zamanı gelecekte olamaz.')
        return value

    def clean(self):
        data = super().clean()
        if data.get('confirm_violation') and (
            not data.get('violation_note', '').strip() or self.instance.user.is_staff
        ):
            raise forms.ValidationError('Askıya alma için öğrenciye ait ihlal kanıtını yazın.')
        return data


@admin.register(GRCAnswerKeyAccess)
class GRCAnswerKeyAccessAdmin(admin.ModelAdmin):
    form = VerificationForm
    change_list_template = 'admin/core/grcanswerkeyaccess/change_list.html'
    fields = ('user', 'course', 'declared_at', 'submitted_at', 'verified_by',
              'downloaded_at', 'telegram_sent_at', 'violation_note', 'confirm_violation',
              'suspended_at', 'suspended_by')
    readonly_fields = ('user', 'course', 'declared_at', 'verified_by', 'downloaded_at',
                       'telegram_sent_at', 'suspended_at', 'suspended_by')
    list_display = ('user', 'course', 'declared_at', 'submitted_at', 'downloaded_at', 'telegram_sent_at', 'suspended_at')
    list_filter = ('course',)
    search_fields = ('user__email', 'user__username', 'course__turkish_name')

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_urls(self):
        return [
            path('paket/', self.admin_site.admin_view(self.bundle), name='grc_answer_key_bundle'),
        ] + super().get_urls()

    def bundle(self, request):
        if not request.user.is_superuser:
            raise PermissionDenied
        if request.method == 'POST':
            upload = request.FILES.get('bundle')
            student = request.POST.get('edition') == 'student'
            label = 'öğrenci çalışma dosyası' if student else 'cevap anahtarı'
            if not upload or upload.size > 200 * 1024 * 1024:
                messages.error(request, 'En fazla 200 MiB boyutlu eğitmen ZIP paketini seçin.')
            else:
                try:
                    count, complete = import_bundle(upload, student=student)
                except (BadZipFile, ValueError, OSError, RuntimeError) as exc:
                    messages.error(request, f'Paket yüklenemedi: {exc}')
                else:
                    if complete:
                        messages.success(request, f'{count} {label} doğrulandı ve özel depoya kaydedildi.')
                    else:
                        messages.info(request, f'{count}/{len(ASSETS)} {label} doğrulandı. Kalan ZIP parçalarını yükleyin.')
                    return redirect(reverse('admin:grc_answer_key_bundle'))
        return render(request, 'admin/core/grcanswerkeyaccess/bundle.html', {
            **self.admin_site.each_context(request), 'title': 'GRC Ustası cevap anahtarı paketi',
            'ready_count': sum(key_path(i).is_file() for i in ASSETS), 'total': len(ASSETS),
            'student_count': sum(student_path(i).is_file() for i in ASSETS),
            'lessons_updated': LearningProgramStep.objects.filter(
                program__slug=PROGRAM_SLUG, order__range=(27, 80), course__description=DESCRIPTION,
            ).count(),
        })

    @transaction.atomic
    def save_model(self, request, obj, form, change):
        prior = GRCAnswerKeyAccess.objects.select_for_update().get(pk=obj.pk)
        obj.downloaded_at = prior.downloaded_at
        obj.telegram_sent_at = prior.telegram_sent_at
        obj.suspended_at = prior.suspended_at
        obj.suspended_by = prior.suspended_by
        if 'submitted_at' in form.changed_data:
            obj.verified_by = request.user if obj.submitted_at else None
        if form.cleaned_data.get('confirm_violation') and not prior.suspended_at:
            if not request.user.is_superuser:
                raise PermissionDenied
            student = CustomUser.objects.select_for_update().get(pk=obj.user_id)
            if student.is_staff or student.is_superuser:
                raise PermissionDenied
            student.is_active = False
            student.save(update_fields=['is_active'])
            from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
            for token in OutstandingToken.objects.filter(user=student):
                BlacklistedToken.objects.get_or_create(token=token)
            obj.suspended_at = timezone.now()
            obj.suspended_by = request.user
        super().save_model(request, obj, form, change)
