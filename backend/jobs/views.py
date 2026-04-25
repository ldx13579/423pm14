from django.db import transaction
from django.db.models import Q, F
from django.utils import timezone
from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny, IsAdminUser

from .models import Job, JobApplication, JobAssignment
from .serializers import (
    JobSerializer, JobCreateSerializer,
    JobApplicationSerializer, JobAssignmentSerializer
)
from users.models import StudentProfile, EmployerProfile


class JobViewSet(viewsets.ModelViewSet):
    serializer_class = JobSerializer
    permission_classes = [IsAuthenticated]
    
    def get_permissions(self):
        if self.action in ['list', 'retrieve', 'recommend', 'search']:
            return [permissions.IsAuthenticated()]
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [permissions.IsAuthenticated()]
        return super().get_permissions()
    
    def get_queryset(self):
        user = self.request.user
        if user.role == 'admin':
            return Job.objects.all()
        elif user.role == 'employer':
            try:
                employer = EmployerProfile.objects.get(user=user)
                return Job.objects.filter(employer=employer)
            except EmployerProfile.DoesNotExist:
                return Job.objects.none()
        return Job.objects.filter(status='open')
    
    def get_serializer_class(self):
        if self.action in ['create', 'update', 'partial_update']:
            return JobCreateSerializer
        return JobSerializer
    
    def perform_create(self, serializer):
        user = self.request.user
        try:
            employer = EmployerProfile.objects.get(user=user)
            serializer.save(employer=employer, status='open')
        except EmployerProfile.DoesNotExist:
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied('只有用工方可以创建岗位')
    
    @action(detail=False, methods=['get'], permission_classes=[IsAuthenticated])
    def search(self, request):
        queryset = Job.objects.filter(status='open')
        
        keyword = request.query_params.get('keyword', '')
        if keyword:
            queryset = queryset.filter(
                Q(title__icontains=keyword) |
                Q(description__icontains=keyword) |
                Q(location__icontains=keyword)
            )
        
        job_type = request.query_params.get('type', '')
        if job_type:
            queryset = queryset.filter(job_type=job_type)
        
        location = request.query_params.get('location', '')
        if location:
            queryset = queryset.filter(location__icontains=location)
        
        min_wage = request.query_params.get('min_wage')
        if min_wage:
            queryset = queryset.filter(hourly_wage__gte=float(min_wage))
        
        page = self.paginate_queryset(queryset.order_by('-created_at'))
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'], permission_classes=[IsAuthenticated])
    def recommend(self, request):
        user = request.user
        if user.role != 'student':
            return Response(
                {'error': '只有学生可以查看推荐岗位'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        try:
            student = StudentProfile.objects.get(user=user)
        except StudentProfile.DoesNotExist:
            return Response(
                {'error': '学生资料不存在'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        jobs = Job.objects.filter(status='open', filled_count__lt=F('vacancies'))
        
        recommended_jobs = []
        for job in jobs:
            score = 0
            
            if student.major:
                if student.major in job.preferred_majors.all():
                    score += 30
            
            student_skills = set(student.skills.values_list('id', flat=True))
            job_skills = set(job.required_skills.values_list('id', flat=True))
            if job_skills:
                matching_skills = student_skills & job_skills
                score += len(matching_skills) * 15
                score += (len(matching_skills) / len(job_skills)) * 20
            
            job_days = set()
            if job.monday_work: job_days.add('monday')
            if job.tuesday_work: job_days.add('tuesday')
            if job.wednesday_work: job_days.add('wednesday')
            if job.thursday_work: job_days.add('thursday')
            if job.friday_work: job_days.add('friday')
            if job.saturday_work: job_days.add('saturday')
            if job.sunday_work: job_days.add('sunday')
            
            available_days = set()
            if student.monday_available: available_days.add('monday')
            if student.tuesday_available: available_days.add('tuesday')
            if student.wednesday_available: available_days.add('wednesday')
            if student.thursday_available: available_days.add('thursday')
            if student.friday_available: available_days.add('friday')
            if student.saturday_available: available_days.add('saturday')
            if student.sunday_available: available_days.add('sunday')
            
            if job_days.issubset(available_days):
                score += 25
            
            if job.daily_start_time >= student.available_start_time and \
               job.daily_end_time <= student.available_end_time:
                score += 10
            
            if score > 0:
                recommended_jobs.append({
                    'job': job,
                    'match_score': score
                })
        
        recommended_jobs.sort(key=lambda x: x['match_score'], reverse=True)
        jobs_only = [item['job'] for item in recommended_jobs]
        
        page = self.paginate_queryset(jobs_only)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            for i, item in enumerate(recommended_jobs[:len(page)]):
                serializer.data[i]['match_score'] = item['match_score']
            return self.get_paginated_response(serializer.data)
        
        serializer = self.get_serializer(jobs_only, many=True)
        for i, item in enumerate(recommended_jobs):
            serializer.data[i]['match_score'] = item['match_score']
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def apply(self, request, pk=None):
        job = self.get_object()
        user = request.user
        
        if user.role != 'student':
            return Response(
                {'error': '只有学生可以申请岗位'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        if not job.is_available():
            return Response(
                {'error': '该岗位不可申请'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            student = StudentProfile.objects.get(user=user)
        except StudentProfile.DoesNotExist:
            return Response(
                {'error': '学生资料不存在'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if JobApplication.objects.filter(job=job, student=student).exists():
            return Response(
                {'error': '您已经申请过该岗位'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        with transaction.atomic():
            application = JobApplication.objects.create(
                job=job,
                student=student,
                status='pending'
            )
            
            if job.vacancies == 1:
                self._handle_single_vacancy(job)
        
        serializer = JobApplicationSerializer(application)
        return Response({
            'message': '申请成功',
            'application': serializer.data
        }, status=status.HTTP_201_CREATED)
    
    def _handle_single_vacancy(self, job):
        applications = JobApplication.objects.filter(
            job=job,
            status='pending'
        ).order_by('-priority_score', 'applied_at')
        
        if applications.exists():
            selected = applications.first()
            
            with transaction.atomic():
                selected.status = 'approved'
                selected.processed_at = timezone.now()
                selected.save()
                
                job.filled_count = 1
                job.status = 'filled'
                job.save()
                
                JobAssignment.objects.create(
                    job=job,
                    student=selected.student,
                    application=selected,
                    start_date=job.work_start_date,
                    status='active'
                )
                
                applications.exclude(pk=selected.pk).update(status='rejected', processed_at=timezone.now())


class JobApplicationViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = JobApplicationSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        user = self.request.user
        if user.role == 'admin':
            return JobApplication.objects.all()
        elif user.role == 'student':
            try:
                student = StudentProfile.objects.get(user=user)
                return JobApplication.objects.filter(student=student)
            except StudentProfile.DoesNotExist:
                return JobApplication.objects.none()
        elif user.role == 'employer':
            try:
                employer = EmployerProfile.objects.get(user=user)
                return JobApplication.objects.filter(job__employer=employer)
            except EmployerProfile.DoesNotExist:
                return JobApplication.objects.none()
        return JobApplication.objects.none()
    
    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def approve(self, request, pk=None):
        application = self.get_object()
        user = request.user
        
        if user.role not in ['admin', 'employer']:
            return Response(
                {'error': '无权限操作'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        if application.status != 'pending':
            return Response(
                {'error': '该申请已处理'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        job = application.job
        if job.filled_count >= job.vacancies:
            return Response(
                {'error': '岗位已招满'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        with transaction.atomic():
            application.status = 'approved'
            application.processed_at = timezone.now()
            application.processed_by = user
            application.save()
            
            job.filled_count += 1
            if job.filled_count >= job.vacancies:
                job.status = 'filled'
            job.save()
            
            JobAssignment.objects.create(
                job=job,
                student=application.student,
                application=application,
                start_date=job.work_start_date,
                status='active'
            )
        
        serializer = self.get_serializer(application)
        return Response({
            'message': '申请已批准',
            'application': serializer.data
        })
    
    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def reject(self, request, pk=None):
        application = self.get_object()
        user = request.user
        
        if user.role not in ['admin', 'employer']:
            return Response(
                {'error': '无权限操作'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        if application.status != 'pending':
            return Response(
                {'error': '该申请已处理'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        application.status = 'rejected'
        application.processed_at = timezone.now()
        application.processed_by = user
        application.save()
        
        serializer = self.get_serializer(application)
        return Response({
            'message': '申请已拒绝',
            'application': serializer.data
        })


class JobAssignmentViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = JobAssignmentSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        user = self.request.user
        if user.role == 'admin':
            return JobAssignment.objects.all()
        elif user.role == 'student':
            try:
                student = StudentProfile.objects.get(user=user)
                return JobAssignment.objects.filter(student=student)
            except StudentProfile.DoesNotExist:
                return JobAssignment.objects.none()
        elif user.role == 'employer':
            try:
                employer = EmployerProfile.objects.get(user=user)
                return JobAssignment.objects.filter(job__employer=employer)
            except EmployerProfile.DoesNotExist:
                return JobAssignment.objects.none()
        return JobAssignment.objects.none()
