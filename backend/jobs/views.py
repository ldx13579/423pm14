from django.db import transaction
from django.db.models import Q, F, Count, Window
from django.db.models.functions import RowNumber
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
from jobs.signals import should_blacklist_employer, blacklist_employer


class JobViewSet(viewsets.ModelViewSet):
    serializer_class = JobSerializer
    permission_classes = [IsAuthenticated]
    
    ORDERING_CHOICES = ['-created_at', '-popularity_score', '-view_count', '-application_count',
                        'popularity_score', 'view_count', 'application_count',
                        '-hourly_wage', 'hourly_wage', 'work_start_date']
    
    def get_permissions(self):
        if self.action in ['list', 'retrieve', 'recommend', 'search', 'popular', 'trending']:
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
    
    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        ordering = request.query_params.get('ordering', '-created_at')
        
        if ordering in self.ORDERING_CHOICES:
            queryset = queryset.order_by(ordering)
        else:
            queryset = queryset.order_by('-created_at')
        
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)
    
    def get_serializer_class(self):
        if self.action in ['create', 'update', 'partial_update']:
            return JobCreateSerializer
        return JobSerializer
    
    def perform_create(self, serializer):
        user = self.request.user
        try:
            employer = EmployerProfile.objects.get(user=user)
            
            if not employer.can_post_jobs():
                from rest_framework.exceptions import PermissionDenied
                raise PermissionDenied('您的账户已被限制发布岗位，请联系管理员')
            
            serializer.save(employer=employer, status='open')
        except EmployerProfile.DoesNotExist:
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied('只有用工方可以创建岗位')
    
    @action(detail=False, methods=['get'], permission_classes=[IsAuthenticated])
    def popular(self, request):
        queryset = self.get_queryset().filter(status='open').order_by('-popularity_score')
        
        limit = request.query_params.get('limit', 10)
        try:
            limit = int(limit)
        except (ValueError, TypeError):
            limit = 10
        
        queryset = queryset[:limit]
        
        serializer = self.get_serializer(queryset, many=True)
        return Response({
            'title': '热门岗位',
            'description': '根据浏览量、申请人数等综合计算的热门岗位',
            'jobs': serializer.data
        })
    
    @action(detail=False, methods=['get'], permission_classes=[IsAuthenticated])
    def trending(self, request):
        from datetime import timedelta
        
        week_ago = timezone.now() - timedelta(days=7)
        
        queryset = self.get_queryset().filter(
            status='open',
            created_at__gte=week_ago
        ).order_by('-popularity_score', '-created_at')
        
        limit = request.query_params.get('limit', 8)
        try:
            limit = int(limit)
        except (ValueError, TypeError):
            limit = 8
        
        queryset = queryset[:limit]
        
        serializer = self.get_serializer(queryset, many=True)
        return Response({
            'title': '本周热门',
            'description': '近一周发布的热门岗位',
            'jobs': serializer.data
        })
    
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
        
        ordering = request.query_params.get('ordering', '-created_at')
        if ordering in self.ORDERING_CHOICES:
            queryset = queryset.order_by(ordering)
        
        page = self.paginate_queryset(queryset)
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
            data = serializer.data
            for i, item in enumerate(recommended_jobs[:len(page)]):
                data[i]['match_score'] = item['match_score']
            return self.get_paginated_response(data)
        
        serializer = self.get_serializer(jobs_only, many=True)
        data = serializer.data
        for i, item in enumerate(recommended_jobs):
            data[i]['match_score'] = item['match_score']
        return Response(data)
    
    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def apply(self, request, pk=None):
        user = request.user
        
        if user.role != 'student':
            return Response(
                {'error': '只有学生可以申请岗位'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        try:
            student = StudentProfile.objects.get(user=user)
        except StudentProfile.DoesNotExist:
            return Response(
                {'error': '学生资料不存在'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        from jobs.signals import check_student_training_requirement
        is_qualified, message = check_student_training_requirement(student)
        if not is_qualified:
            return Response(
                {'error': f'报名资格验证失败：{message}'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        with transaction.atomic():
            try:
                job = Job.objects.select_for_update().get(pk=pk)
            except Job.DoesNotExist:
                return Response(
                    {'error': '岗位不存在'},
                    status=status.HTTP_404_NOT_FOUND
                )
            
            if not job.is_available():
                return Response(
                    {'error': '该岗位不可申请'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            if not job.employer.can_post_jobs():
                return Response(
                    {'error': '该用工方已被限制发布岗位'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            if JobApplication.objects.filter(job=job, student=student).exists():
                return Response(
                    {'error': '您已经申请过该岗位'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            application = JobApplication.objects.create(
                job=job,
                student=student,
                status='pending'
            )
            
            if job.vacancies == 1:
                result = self._auto_approve_by_priority(job)
                if result['approved_count'] > 0:
                    return Response({
                        'message': '申请成功，系统已自动完成审批',
                        'application': JobApplicationSerializer(application).data,
                        'result': result
                    }, status=status.HTTP_201_CREATED)
        
        serializer = JobApplicationSerializer(application)
        return Response({
            'message': '申请成功，请等待审批',
            'application': serializer.data
        }, status=status.HTTP_201_CREATED)
    
    def _auto_approve_by_priority(self, job):
        with transaction.atomic():
            job = Job.objects.select_for_update().get(pk=job.pk)
            
            if job.filled_count >= job.vacancies:
                return {
                    'approved_count': 0,
                    'rejected_count': 0,
                    'message': '岗位已满'
                }
            
            available_slots = job.vacancies - job.filled_count
            
            pending_apps = list(JobApplication.objects.select_for_update().filter(
                job=job,
                status='pending'
            ).order_by('-priority_score', 'applied_at'))
            
            if not pending_apps:
                return {
                    'approved_count': 0,
                    'rejected_count': 0,
                    'message': '没有待处理申请'
                }
            
            apps_to_approve = pending_apps[:available_slots]
            apps_to_reject = pending_apps[available_slots:]
            
            approved_count = 0
            now = timezone.now()
            
            for app in apps_to_approve:
                app.status = 'approved'
                app.processed_at = now
                app.save(update_fields=['status', 'processed_at'])
                
                JobAssignment.objects.create(
                    job=job,
                    student=app.student,
                    application=app,
                    start_date=job.work_start_date,
                    status='active'
                )
                
                approved_count += 1
            
            Job.objects.filter(pk=job.pk).update(
                filled_count=F('filled_count') + approved_count
            )
            
            if approved_count > 0:
                updated_job = Job.objects.get(pk=job.pk)
                if updated_job.filled_count >= updated_job.vacancies:
                    Job.objects.filter(pk=job.pk).update(status='filled')
                    
                    apps_to_reject = pending_apps[approved_count:]
                    for app in apps_to_reject:
                        app.status = 'rejected'
                        app.processed_at = now
                        app.save(update_fields=['status', 'processed_at'])
            
            return {
                'approved_count': approved_count,
                'rejected_count': len(apps_to_reject),
                'message': f'自动批准了 {approved_count} 个申请'
            }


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
    
    @action(detail=False, methods=['post'], permission_classes=[IsAuthenticated])
    def auto_approve(self, request):
        user = request.user
        job_id = request.data.get('job_id')
        
        if not job_id:
            return Response(
                {'error': '请提供岗位ID'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if user.role not in ['admin', 'employer']:
            return Response(
                {'error': '无权限操作'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        with transaction.atomic():
            try:
                job = Job.objects.select_for_update().get(pk=job_id)
            except Job.DoesNotExist:
                return Response(
                    {'error': '岗位不存在'},
                    status=status.HTTP_404_NOT_FOUND
                )
            
            if user.role == 'employer':
                try:
                    employer = EmployerProfile.objects.get(user=user)
                    if job.employer_id != employer.id:
                        return Response(
                            {'error': '只能审批自己发布的岗位'},
                            status=status.HTTP_403_FORBIDDEN
                        )
                except EmployerProfile.DoesNotExist:
                    return Response(
                        {'error': '用工方资料不存在'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
            
            job_viewset = JobViewSet(request=request)
            result = job_viewset._auto_approve_by_priority(job)
            
            return Response({
                'message': '自动审批完成',
                'result': result
            })
    
    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def approve(self, request, pk=None):
        user = request.user
        
        if user.role not in ['admin', 'employer']:
            return Response(
                {'error': '无权限操作'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        with transaction.atomic():
            try:
                application = JobApplication.objects.select_for_update().get(pk=pk)
            except JobApplication.DoesNotExist:
                return Response(
                    {'error': '申请不存在'},
                    status=status.HTTP_404_NOT_FOUND
                )
            
            if application.status != 'pending':
                return Response(
                    {'error': '该申请已处理'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            job = Job.objects.select_for_update().get(pk=application.job_id)
            
            if job.filled_count >= job.vacancies:
                return Response(
                    {'error': '岗位已招满'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            pending_apps = list(JobApplication.objects.select_for_update().filter(
                job=job,
                status='pending'
            ).order_by('-priority_score', 'applied_at'))
            
            current_index = None
            for i, app in enumerate(pending_apps):
                if app.id == application.id:
                    current_index = i
                    break
            
            if current_index is not None and current_index > 0:
                higher_priority_apps = pending_apps[:current_index]
                return Response(
                    {
                        'error': '存在优先级更高的待处理申请',
                        'higher_priority_count': len(higher_priority_apps),
                        'suggestion': '建议使用 auto_approve 按优先级自动审批'
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            application.status = 'approved'
            application.processed_at = timezone.now()
            application.processed_by = user
            application.save(update_fields=['status', 'processed_at', 'processed_by'])
            
            Job.objects.filter(pk=job.pk).update(
                filled_count=F('filled_count') + 1
            )
            
            updated_count = Job.objects.filter(
                pk=job.pk,
                filled_count__gte=F('vacancies')
            ).update(status='filled')
            
            if updated_count > 0:
                pending_apps = list(JobApplication.objects.select_for_update().filter(
                    job=job,
                    status='pending'
                ))
                now = timezone.now()
                for app in pending_apps:
                    app.status = 'rejected'
                    app.processed_at = now
                    app.save(update_fields=['status', 'processed_at'])
            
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
        user = request.user
        
        if user.role not in ['admin', 'employer']:
            return Response(
                {'error': '无权限操作'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        with transaction.atomic():
            try:
                application = JobApplication.objects.select_for_update().get(pk=pk)
            except JobApplication.DoesNotExist:
                return Response(
                    {'error': '申请不存在'},
                    status=status.HTTP_404_NOT_FOUND
                )
            
            if application.status != 'pending':
                return Response(
                    {'error': '该申请已处理'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            application.status = 'rejected'
            application.processed_at = timezone.now()
            application.processed_by = user
            application.save(update_fields=['status', 'processed_at', 'processed_by'])
        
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
