from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.hashers import check_password
from rest_framework import status, permissions, generics, viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework.permissions import IsAuthenticated, AllowAny, IsAdminUser

from .models import Major, Skill, StudentProfile, EmployerProfile
from .serializers import (
    UserSerializer, UserRegistrationSerializer, LoginSerializer,
    PasswordChangeSerializer, MajorSerializer, SkillSerializer,
    StudentProfileSerializer, StudentProfileUpdateSerializer,
    EmployerProfileSerializer, EmployerProfileUpdateSerializer
)

User = get_user_model()


@api_view(['POST'])
@permission_classes([AllowAny])
def register(request):
    serializer = UserRegistrationSerializer(data=request.data)
    if serializer.is_valid():
        user = serializer.save()
        refresh = RefreshToken.for_user(user)
        
        profile_data = None
        if user.role == 'student':
            profile, _ = StudentProfile.objects.get_or_create(
                user=user,
                defaults={'student_id': f'ST{user.id}'}
            )
            profile_data = StudentProfileSerializer(profile).data
        elif user.role == 'employer':
            profile, _ = EmployerProfile.objects.get_or_create(
                user=user,
                defaults={'company_name': user.username}
            )
            profile_data = EmployerProfileSerializer(profile).data
        
        return Response({
            'message': '注册成功',
            'user': UserSerializer(user).data,
            'profile': profile_data,
            'tokens': {
                'refresh': str(refresh),
                'access': str(refresh.access_token),
            }
        }, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
@permission_classes([AllowAny])
def login(request):
    serializer = LoginSerializer(data=request.data)
    if serializer.is_valid():
        username = serializer.validated_data['username']
        password = serializer.validated_data['password']
        
        user = authenticate(username=username, password=password)
        if user:
            if not user.is_active:
                return Response(
                    {'error': '账户已被禁用'},
                    status=status.HTTP_403_FORBIDDEN
                )
            
            refresh = RefreshToken.for_user(user)
            
            profile_data = None
            if user.role == 'student':
                try:
                    profile = StudentProfile.objects.get(user=user)
                    profile_data = StudentProfileSerializer(profile).data
                except StudentProfile.DoesNotExist:
                    pass
            elif user.role == 'employer':
                try:
                    profile = EmployerProfile.objects.get(user=user)
                    profile_data = EmployerProfileSerializer(profile).data
                except EmployerProfile.DoesNotExist:
                    pass
            
            return Response({
                'message': '登录成功',
                'user': UserSerializer(user).data,
                'profile': profile_data,
                'tokens': {
                    'refresh': str(refresh),
                    'access': str(refresh.access_token),
                }
            }, status=status.HTTP_200_OK)
        return Response(
            {'error': '用户名或密码错误'},
            status=status.HTTP_401_UNAUTHORIZED
        )
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def logout(request):
    try:
        refresh_token = request.data.get('refresh')
        if refresh_token:
            token = RefreshToken(refresh_token)
            token.blacklist()
        return Response({'message': '登出成功'}, status=status.HTTP_200_OK)
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def change_password(request):
    serializer = PasswordChangeSerializer(data=request.data)
    if serializer.is_valid():
        user = request.user
        old_password = serializer.validated_data['old_password']
        
        if not check_password(old_password, user.password):
            return Response(
                {'old_password': ['原密码错误']},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        user.set_password(serializer.validated_data['new_password'])
        user.save()
        
        return Response({'message': '密码修改成功'}, status=status.HTTP_200_OK)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET', 'PUT'])
@permission_classes([IsAuthenticated])
def current_user(request):
    user = request.user
    
    if request.method == 'GET':
        profile_data = None
        if user.role == 'student':
            try:
                profile = StudentProfile.objects.get(user=user)
                profile_data = StudentProfileSerializer(profile).data
            except StudentProfile.DoesNotExist:
                pass
        elif user.role == 'employer':
            try:
                profile = EmployerProfile.objects.get(user=user)
                profile_data = EmployerProfileSerializer(profile).data
            except EmployerProfile.DoesNotExist:
                pass
        
        return Response({
            'user': UserSerializer(user).data,
            'profile': profile_data
        })
    
    elif request.method == 'PUT':
        serializer = UserSerializer(user, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class MajorViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Major.objects.all()
    serializer_class = MajorSerializer
    permission_classes = [AllowAny]


class SkillViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Skill.objects.all()
    serializer_class = SkillSerializer
    permission_classes = [AllowAny]


class StudentProfileViewSet(viewsets.ModelViewSet):
    serializer_class = StudentProfileSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        user = self.request.user
        if user.role == 'admin':
            return StudentProfile.objects.all()
        return StudentProfile.objects.filter(user=user)
    
    def get_serializer_class(self):
        if self.action in ['update', 'partial_update']:
            return StudentProfileUpdateSerializer
        return StudentProfileSerializer
    
    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class EmployerProfileViewSet(viewsets.ModelViewSet):
    serializer_class = EmployerProfileSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        user = self.request.user
        if user.role == 'admin':
            return EmployerProfile.objects.all()
        return EmployerProfile.objects.filter(user=user)
    
    def get_serializer_class(self):
        if self.action in ['update', 'partial_update']:
            return EmployerProfileUpdateSerializer
        return EmployerProfileSerializer
    
    def perform_create(self, serializer):
        serializer.save(user=self.request.user)
