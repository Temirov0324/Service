from rest_framework import permissions


class IsAdminOrOwner(permissions.BasePermission):
    """
    Custom permission to only allow admins to view all users
    or users to view their own profile.
    """
    
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated
    
    def has_object_permission(self, request, view, obj):
        # Admin can access all users
        if request.user.role == 'admin':
            return True
        
        # Users can only access their own data
        return obj == request.user


class IsWorker(permissions.BasePermission):
    """
    Custom permission to check if user is a worker.
    """
    
    def has_permission(self, request, view):
        return (
            request.user and 
            request.user.is_authenticated and 
            request.user.role == 'worker'
        )


class IsClient(permissions.BasePermission):
    """
    Custom permission to check if user is a client.
    """
    
    def has_permission(self, request, view):
        return (
            request.user and 
            request.user.is_authenticated and 
            request.user.role == 'client'
        )


class IsAdminUser(permissions.BasePermission):
    """
    Custom permission to check if user is an admin.
    """
    
    def has_permission(self, request, view):
        return (
            request.user and 
            request.user.is_authenticated and 
            request.user.role == 'admin'
        )