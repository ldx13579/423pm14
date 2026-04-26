from rest_framework import serializers
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from .models import Major, Skill, StudentProfile, EmployerProfile

User = get_user_model()


class MajorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Major
        fields = ['id', 'name', 'description']


class SkillSerializer(serializers.ModelSerializer):
    class Meta:
        model = Skill
        fields = ['id', 'name', 'description']


class UserSerializer(serializers.ModelSerializer):
    role_display = serializers.CharField(source='get_role_display', read_only=True)
    
    class Meta:
        model = User
        fields = [
            'id', 'username', 'email', 'phone', 'role', 'role_display',
            'first_name', 'last_name', 'avatar', 'is_active', 'created_at'
        ]
        read_only_fields = ['id', 'is_active', 'created_at']


class UserRegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=True, validators=[validate_password])
    password2 = serializers.CharField(write_only=True, required=True)
    role = serializers.ChoiceField(choices=User.ROLE_CHOICES, required=True)
    
    class Meta:
        model = User
        fields = [
            'username', 'email', 'password', 'password2',
            'role', 'phone', 'first_name', 'last_name'
        ]
    
    def validate(self, attrs):
        if attrs['password'] != attrs['password2']:
            raise serializers.ValidationError({"password": "两次密码不一致"})
        return attrs
    
    def create(self, validated_data):
        validated_data.pop('password2')
        user = User.objects.create_user(**validated_data)
        return user


class StudentProfileSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    major_name = serializers.CharField(source='major.name', read_only=True)
    skills_display = serializers.SerializerMethodField()
    available_days = serializers.SerializerMethodField()
    grade_display = serializers.CharField(source='get_grade_display', read_only=True)
    
    class Meta:
        model = StudentProfile
        fields = [
            'id', 'user', 'student_id', 'major', 'major_name', 'grade', 'grade_display',
            'skills', 'skills_display', 'credit_score', 'total_work_hours',
            'monday_available', 'tuesday_available', 'wednesday_available',
            'thursday_available', 'friday_available', 'saturday_available', 'sunday_available',
            'available_days', 'available_start_time', 'available_end_time'
        ]
        read_only_fields = ['id', 'credit_score', 'total_work_hours']
    
    def get_skills_display(self, obj):
        return [{'id': s.id, 'name': s.name} for s in obj.skills.all()]
    
    def get_available_days(self, obj):
        return obj.get_available_days()


class StudentProfileUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = StudentProfile
        fields = [
            'student_id', 'major', 'grade', 'skills',
            'monday_available', 'tuesday_available', 'wednesday_available',
            'thursday_available', 'friday_available', 'saturday_available', 'sunday_available',
            'available_start_time', 'available_end_time'
        ]


class EmployerProfileSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    company_type_display = serializers.CharField(source='get_company_type_display', read_only=True)
    
    class Meta:
        model = EmployerProfile
        fields = [
            'id', 'user', 'company_name', 'company_type', 'company_type_display',
            'contact_person', 'contact_phone', 'address', 'description',
            'average_rating', 'rating_count'
        ]
        read_only_fields = ['id', 'average_rating', 'rating_count']


class EmployerProfileUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmployerProfile
        fields = [
            'company_name', 'company_type', 'contact_person',
            'contact_phone', 'address', 'description'
        ]


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField(required=True)
    password = serializers.CharField(required=True, write_only=True)


class PasswordChangeSerializer(serializers.Serializer):
    old_password = serializers.CharField(required=True, write_only=True)
    new_password = serializers.CharField(required=True, write_only=True, validators=[validate_password])
    new_password2 = serializers.CharField(required=True, write_only=True)
    
    def validate(self, attrs):
        if attrs['new_password'] != attrs['new_password2']:
            raise serializers.ValidationError({"new_password": "两次密码不一致"})
        return attrs
