from rest_framework import serializers
from .models import Job, JobApplication, JobAssignment
from users.serializers import UserSerializer, EmployerProfileSerializer, StudentProfileSerializer
from users.models import EmployerProfile, StudentProfile, Major, Skill


class JobSerializer(serializers.ModelSerializer):
    employer_name = serializers.CharField(source='employer.company_name', read_only=True)
    employer = EmployerProfileSerializer(read_only=True)
    employer_id = serializers.PrimaryKeyRelatedField(
        queryset=EmployerProfile.objects.all(),
        source='employer',
        write_only=True
    )
    required_skills_display = serializers.SerializerMethodField()
    preferred_majors_display = serializers.SerializerMethodField()
    work_days = serializers.SerializerMethodField()
    job_type_display = serializers.CharField(source='get_job_type_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    is_available = serializers.BooleanField(read_only=True)
    
    class Meta:
        model = Job
        fields = [
            'id', 'employer', 'employer_id', 'employer_name',
            'title', 'description', 'requirements', 'job_type', 'job_type_display',
            'location', 'address', 'latitude', 'longitude',
            'hourly_wage', 'required_skills', 'required_skills_display',
            'preferred_majors', 'preferred_majors_display',
            'work_start_date', 'work_end_date', 'daily_start_time', 'daily_end_time',
            'monday_work', 'tuesday_work', 'wednesday_work',
            'thursday_work', 'friday_work', 'saturday_work', 'sunday_work',
            'work_days', 'vacancies', 'filled_count', 'status', 'status_display',
            'application_deadline', 'is_available', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'filled_count', 'is_available']
    
    def get_required_skills_display(self, obj):
        return [{'id': s.id, 'name': s.name} for s in obj.required_skills.all()]
    
    def get_preferred_majors_display(self, obj):
        return [{'id': m.id, 'name': m.name} for m in obj.preferred_majors.all()]
    
    def get_work_days(self, obj):
        return obj.get_work_days()


class JobCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Job
        fields = [
            'title', 'description', 'requirements', 'job_type',
            'location', 'address', 'latitude', 'longitude',
            'hourly_wage', 'required_skills', 'preferred_majors',
            'work_start_date', 'work_end_date', 'daily_start_time', 'daily_end_time',
            'monday_work', 'tuesday_work', 'wednesday_work',
            'thursday_work', 'friday_work', 'saturday_work', 'sunday_work',
            'vacancies', 'application_deadline'
        ]


class JobApplicationSerializer(serializers.ModelSerializer):
    job = JobSerializer(read_only=True)
    job_id = serializers.PrimaryKeyRelatedField(
        queryset=Job.objects.all(),
        source='job',
        write_only=True
    )
    student = StudentProfileSerializer(read_only=True)
    student_id = serializers.PrimaryKeyRelatedField(
        queryset=StudentProfile.objects.all(),
        source='student',
        write_only=True,
        required=False
    )
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    
    class Meta:
        model = JobApplication
        fields = [
            'id', 'job', 'job_id', 'student', 'student_id',
            'status', 'status_display', 'priority_score',
            'applied_at', 'processed_at'
        ]
        read_only_fields = ['id', 'status', 'priority_score', 'applied_at', 'processed_at']


class JobAssignmentSerializer(serializers.ModelSerializer):
    job = JobSerializer(read_only=True)
    student = StudentProfileSerializer(read_only=True)
    application = JobApplicationSerializer(read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    
    class Meta:
        model = JobAssignment
        fields = [
            'id', 'job', 'student', 'application',
            'status', 'status_display', 'actual_work_hours',
            'start_date', 'end_date', 'created_at', 'completed_at'
        ]
        read_only_fields = ['id', 'actual_work_hours', 'created_at', 'completed_at']
