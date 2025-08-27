import logging
from rest_framework import status, generics, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from django_filters.rest_framework import DjangoFilterBackend
from django.contrib.auth import authenticate
from drf_spectacular.utils import extend_schema, OpenApiParameter

from .models import CustomUser
from .serializers import (
    UserRegistrationSerializer, UserLoginSerializer,
    UserProfileSerializer, UserListSerializer,
    UserRoleUpdateSerializer
)
from .permissions import IsAdminOrOwner

logger = logging.getLogger('apps.users')


class UserRegistrationView(generics.CreateAPIView):
    queryset = CustomUser.objects.all()
    serializer_class = UserRegistrationSerializer
    permission_classes = [permissions.AllowAny]
    
    @extend_schema(
        summary="User Registration",
        description="Register a new user (client, worker, or admin)",
        tags=["Authentication"]
    )
    def post(self, request, *args, **kwargs):
        try:
            serializer = self.get_serializer(data=request.data)
            if serializer.is_valid():
                user = serializer.save()
                
                # Create JWT tokens
                refresh = RefreshToken.for_user(user)
                access_token = refresh.access_token
                
                logger.info(f"New user registered: {user.username} ({user.role})")
                
                return Response({
                    'success': True,
                    'message': 'User registered successfully',
                    'user': UserProfileSerializer(user).data,
                    'tokens': {
                        'access': str(access_token),
                        'refresh': str(refresh)
                    }
                }, status=status.HTTP_201_CREATED)
            
            return Response({
                'success': False,
                'message': 'Registration failed',
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
            
        except Exception as e:
            logger.error(f"Registration error: {str(e)}")
            return Response({
                'success': False,
                'message': 'Internal server error'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@extend_schema(
    summary="User Login",
    description="Authenticate user and return JWT tokens",
    tags=["Authentication"]
)
@api_view(['POST'])
@permission_classes([permissions.AllowAny])
def login_view(request):
    try:
        serializer = UserLoginSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.validated_data['user']
            
            # Create JWT tokens
            refresh = RefreshToken.for_user(user)
            access_token = refresh.access_token
            
            logger.info(f"User logged in: {user.username}")
            
            return Response({
                'success': True,
                'message': 'Login successful',
                'user': UserProfileSerializer(user).data,
                'tokens': {
                    'access': str(access_token),
                    'refresh': str(refresh)
                }
            }, status=status.HTTP_200_OK)
        
        return Response({
            'success': False,
            'message': 'Login failed',
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)
        
    except Exception as e:
        logger.error(f"Login error: {str(e)}")
        return Response({
            'success': False,
            'message': 'Internal server error'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class UserProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = UserProfileSerializer
    permission_classes = [IsAuthenticated]
    
    def get_object(self):
        return self.request.user
    
    @extend_schema(
        summary="Get User Profile",
        description="Get current user's profile information",
        tags=["User Management"]
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)
    
    @extend_schema(
        summary="Update User Profile",
        description="Update current user's profile information",
        tags=["User Management"]
    )
    def patch(self, request, *args, **kwargs):
        return super().patch(request, *args, **kwargs)


class UserListView(generics.ListAPIView):
    queryset = CustomUser.objects.all()
    serializer_class = UserListSerializer
    permission_classes = [IsAdminUser]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['role', 'specialty', 'gender', 'is_active']
    search_fields = ['username', 'email']
    ordering_fields = ['created_at', 'username']
    ordering = ['-created_at']
    
    @extend_schema(
        summary="List All Users",
        description="Get paginated list of all users (admin only)",
        tags=["User Management"],
        parameters=[
            OpenApiParameter('role', str, description='Filter by user role'),
            OpenApiParameter('specialty', str, description='Filter by worker specialty'),
            OpenApiParameter('gender', str, description='Filter by gender'),
            OpenApiParameter('is_active', bool, description='Filter by active status'),
        ]
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


@extend_schema(
    summary="Update User Role",
    description="Update user role (admin only)",
    tags=["User Management"]
)
@api_view(['PATCH'])
@permission_classes([IsAdminUser])
def update_user_role(request, user_id):
    try:
        user = CustomUser.objects.get(id=user_id)
        serializer = UserRoleUpdateSerializer(user, data=request.data, partial=True)
        
        if serializer.is_valid():
            serializer.save()
            logger.info(f"User role updated: {user.username} -> {request.data.get('role')}")
            
            return Response({
                'success': True,
                'message': 'User role updated successfully',
                'user': UserProfileSerializer(user).data
            }, status=status.HTTP_200_OK)
        
        return Response({
            'success': False,
            'message': 'Invalid data',
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)
        
    except CustomUser.DoesNotExist:
        return Response({
            'success': False,
            'message': 'User not found'
        }, status=status.HTTP_404_NOT_FOUND)
    except Exception as e:
        logger.error(f"Role update error: {str(e)}")
        return Response({
            'success': False,
            'message': 'Internal server error'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@extend_schema(
    summary="Get Available Workers",
    description="Get list of workers filtered by specialty and gender",
    tags=["User Management"]
)
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_workers(request):
    try:
        specialty = request.GET.get('specialty')
        gender = request.GET.get('gender')
        
        workers = CustomUser.objects.filter(role='worker', is_active=True)
        
        if specialty:
            workers = workers.filter(specialty=specialty)
        if gender:
            workers = workers.filter(gender=gender)
        
        serializer = UserListSerializer(workers, many=True)
        
        return Response({
            'success': True,
            'data': {
                'workers': serializer.data,
                'count': workers.count()
            }
        }, status=status.HTTP_200_OK)
        
    except Exception as e:
        logger.error(f"Get workers error: {str(e)}")
        return Response({
            'success': False,
            'message': 'Internal server error'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)