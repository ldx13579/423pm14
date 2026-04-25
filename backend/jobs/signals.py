from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver
from django.utils import timezone
from django.db import transaction
from django.db.models import F

from .models import Job, JobApplication, JobAssignment


@receiver(pre_save, sender=JobApplication)
def job_application_pre_save(sender, instance, **kwargs):
    if instance.pk:
        try:
            old_instance = JobApplication.objects.get(pk=instance.pk)
            instance._old_status = old_instance.status
        except JobApplication.DoesNotExist:
            instance._old_status = None
    else:
        instance._old_status = None


@receiver(post_save, sender=JobApplication)
def job_application_post_save(sender, instance, created, **kwargs):
    old_status = getattr(instance, '_old_status', None)
    new_status = instance.status
    
    if old_status == new_status:
        return
    
    if new_status == 'approved':
        handle_application_approved(instance)
    elif new_status == 'rejected':
        handle_application_rejected(instance)
    elif new_status == 'cancelled':
        handle_application_cancelled(instance)


def handle_application_approved(application):
    with transaction.atomic():
        job = Job.objects.select_for_update().get(pk=application.job_id)
        
        if job.filled_count >= job.vacancies:
            return
        
        Job.objects.filter(pk=job.pk).update(
            filled_count=F('filled_count') + 1
        )
        
        JobAssignment.objects.get_or_create(
            application=application,
            defaults={
                'job': job,
                'student': application.student,
                'start_date': job.work_start_date,
                'status': 'active'
            }
        )
        
        if application.processed_at is None:
            application.processed_at = timezone.now()
            JobApplication.objects.filter(pk=application.pk).update(
                processed_at=application.processed_at
            )
        
        updated_count = Job.objects.filter(
            pk=job.pk,
            filled_count__gte=F('vacancies')
        ).update(status='filled')
        
        if updated_count > 0:
            JobApplication.objects.filter(
                job=job,
                status='pending'
            ).update(
                status='rejected',
                processed_at=timezone.now()
            )


def handle_application_rejected(application):
    if application.processed_at is None:
        application.processed_at = timezone.now()
        JobApplication.objects.filter(pk=application.pk).update(
            processed_at=application.processed_at
        )


def handle_application_cancelled(application):
    pass


@receiver(post_save, sender=JobAssignment)
def job_assignment_post_save(sender, instance, created, **kwargs):
    if created:
        handle_assignment_created(instance)


def handle_assignment_created(assignment):
    student = assignment.student
    if student:
        student.total_work_hours = float(student.total_work_hours or 0)
        student.save(update_fields=['total_work_hours'])


@receiver(pre_save, sender=Job)
def job_pre_save(sender, instance, **kwargs):
    if instance.pk:
        try:
            old_instance = Job.objects.get(pk=instance.pk)
            instance._old_status = old_instance.status
            instance._old_filled_count = old_instance.filled_count
        except Job.DoesNotExist:
            instance._old_status = None
            instance._old_filled_count = 0
    else:
        instance._old_status = None
        instance._old_filled_count = 0


@receiver(post_save, sender=Job)
def job_post_save(sender, instance, created, **kwargs):
    if created:
        return
    
    old_status = getattr(instance, '_old_status', None)
    new_status = instance.status
    
    if old_status == new_status:
        return
    
    if new_status == 'filled':
        handle_job_marked_as_filled(instance)
    elif new_status == 'closed':
        handle_job_marked_as_closed(instance)
    elif old_status in ['filled', 'closed'] and new_status == 'open':
        handle_job_reopened(instance)


def handle_job_marked_as_filled(job):
    with transaction.atomic():
        pending_apps = JobApplication.objects.select_for_update().filter(
            job=job,
            status='pending'
        )
        now = timezone.now()
        for app in pending_apps:
            app.status = 'rejected'
            app.processed_at = now
            app.save(update_fields=['status', 'processed_at'])
        
        approved_without_assignment = JobApplication.objects.filter(
            job=job,
            status='approved'
        ).exclude(assignment__isnull=False)
        
        for app in approved_without_assignment:
            JobAssignment.objects.get_or_create(
                application=app,
                defaults={
                    'job': job,
                    'student': app.student,
                    'start_date': job.work_start_date,
                    'status': 'active'
                }
            )
        
        actual_filled = JobAssignment.objects.filter(job=job, status='active').count()
        Job.objects.filter(pk=job.pk).update(filled_count=actual_filled)


def handle_job_marked_as_closed(job):
    with transaction.atomic():
        pending_apps = JobApplication.objects.select_for_update().filter(
            job=job,
            status='pending'
        )
        now = timezone.now()
        for app in pending_apps:
            app.status = 'rejected'
            app.processed_at = now
            app.save(update_fields=['status', 'processed_at'])


def handle_job_reopened(job):
    pass
