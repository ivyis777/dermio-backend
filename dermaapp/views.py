from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from django.conf import settings
from .firebase_auth import (
    create_firebase_user, 
    verify_firebase_token, 
    update_firebase_user,
    delete_firebase_user
)
from django.contrib.auth.models import User
from .models import Doctor,Patient
from django.db.models import Q
import logging

logger = logging.getLogger(__name__)


@api_view(['POST'])
def register_user(request):
    """
    Register a new user - Creates user in both Firebase and Django DB
    
    Expected JSON:
    {
        "email": "user@example.com",
        "password": "securePassword123",
        "full_name": "John Doe",
        "phone_number": "+919876543210"  (optional, must include country code)
    }
    """
    email = request.data.get('email')
    password = request.data.get('password')
    full_name = request.data.get('full_name')
    phone_number = request.data.get('phone_number', '')
    
    # Validation
    if not email or not password or not full_name:
        return Response(
            {'error': 'email, password, and full_name are required'}, 
            status=status.HTTP_400_BAD_REQUEST
        )
    
    if len(password) < 6:
        return Response(
            {'error': 'Password must be at least 6 characters'}, 
            status=status.HTTP_400_BAD_REQUEST
        )
    
    # Create user in Firebase
    firebase_result = create_firebase_user(
        email=email,
        password=password,
        full_name=full_name,
        phone_number=phone_number if phone_number else None
    )
    
    if not firebase_result['success']:
        return Response(
            {'error': firebase_result['error']}, 
            status=status.HTTP_400_BAD_REQUEST
        )
    
    # Create patient record in Django DB
    try:
        patient = Patient.objects.create(
            firebase_uid=firebase_result['uid'],
            email=email,
            full_name=full_name,
            phone_number=phone_number
        )
        
        return Response({
            'message': 'User registered successfully',
            'user': {
                'firebase_uid': patient.firebase_uid,
                'email': patient.email,
                'full_name': patient.full_name,
                'phone_number': patient.phone_number
            }
        }, status=status.HTTP_201_CREATED)
        
    except Exception as e:
        # If Django DB creation fails, delete the Firebase user (rollback)
        delete_firebase_user(firebase_result['uid'])
        return Response(
            {'error': f'Database error: {str(e)}'}, 
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['POST'])
def login_user(request):
    """
    Login user - Verify Firebase token and return user info
    
    Expected Headers:
    Authorization: Bearer <firebase_id_token>
    """
    firebase_uid = request.data.get('firebase_uid')

    if not firebase_uid:
        return Response(
            {'error': 'firebase_uid is required'}, 
            status=status.HTTP_400_BAD_REQUEST
        )
    
    # Get or create patient in Django DB
    try:
        patient = Patient.objects.get(firebase_uid=firebase_uid)
        
        return Response({
            'message': 'Login successful',
            'user': {
                'firebase_uid': patient.firebase_uid,
                'email': patient.email,
                'full_name': patient.full_name,
                'phone_number': patient.phone_number,
            }
        })
        
    except Patient.DoesNotExist:
        return Response(
            {'error': 'User not found in database. Please register first.'}, 
            status=status.HTTP_404_NOT_FOUND
        )


@api_view(['PUT'])
def update_user_profile(request):
    """
    Update user profile - Updates both Firebase and Django DB
    
    Expected Headers:
    Authorization: Bearer <firebase_id_token>
    
    Expected JSON (all optional):
    {
        "full_name": "Updated Name",
        "phone_number": "+919876543210",
        "password": "newPassword123",
        "date_of_birth": "1990-01-01",
        "gender": "MALE"
    }
    """
    auth_header = request.headers.get('Authorization', '')
    
    if not auth_header.startswith('Bearer '):
        return Response(
            {'error': 'No token provided'}, 
            status=status.HTTP_401_UNAUTHORIZED
        )
    
    id_token = auth_header.replace('Bearer ', '')
    result = verify_firebase_token(id_token)
    
    if not result['success']:
        return Response(
            {'error': 'Invalid token'}, 
            status=status.HTTP_401_UNAUTHORIZED
        )
    
    firebase_uid = result['uid']
    
    # Get patient from DB
    try:
        patient = Patient.objects.get(firebase_uid=firebase_uid)
    except Patient.DoesNotExist:
        return Response(
            {'error': 'User not found'}, 
            status=status.HTTP_404_NOT_FOUND
        )
    
    # Update Firebase if password or display_name changed
    full_name = request.data.get('full_name')
    password = request.data.get('password')
    phone_number = request.data.get('phone_number')
    
    if full_name or password or phone_number:
        firebase_update = update_firebase_user(
            uid=firebase_uid,
            display_name=full_name,
            password=password,
            phone_number=phone_number
        )
        
        if not firebase_update['success']:
            return Response(
                {'error': firebase_update['error']}, 
                status=status.HTTP_400_BAD_REQUEST
            )
    
    # Update Django DB
    if full_name:
        patient.full_name = full_name
    if phone_number:
        patient.phone_number = phone_number
    if 'date_of_birth' in request.data:
        patient.date_of_birth = request.data['date_of_birth']
    if 'gender' in request.data:
        patient.gender = request.data['gender']
    
    patient.save()
    
    return Response({
        'message': 'Profile updated successfully',
        'user': {
            'firebase_uid': patient.firebase_uid,
            'email': patient.email,
            'full_name': patient.full_name,
            'phone_number': patient.phone_number,
            'date_of_birth': str(patient.date_of_birth) if patient.date_of_birth else None,
            'gender': patient.gender
        }
    })


@api_view(['DELETE'])
def delete_user_account(request):
    """
    Delete user account - Removes from both Firebase and Django DB
    
    Expected Headers:
    Authorization: Bearer <firebase_id_token>
    """
    auth_header = request.headers.get('Authorization', '')
    
    if not auth_header.startswith('Bearer '):
        return Response(
            {'error': 'No token provided'}, 
            status=status.HTTP_401_UNAUTHORIZED
        )
    
    id_token = auth_header.replace('Bearer ', '')
    result = verify_firebase_token(id_token)
    
    if not result['success']:
        return Response(
            {'error': 'Invalid token'}, 
            status=status.HTTP_401_UNAUTHORIZED
        )
    
    firebase_uid = result['uid']
    
    # Delete from Django DB
    try:
        patient = Patient.objects.get(firebase_uid=firebase_uid)
        patient.delete()
    except Patient.DoesNotExist:
        pass  # Continue to delete from Firebase anyway
    
    # Delete from Firebase
    firebase_delete = delete_firebase_user(firebase_uid)
    
    if not firebase_delete['success']:
        return Response(
            {'error': firebase_delete['error']}, 
            status=status.HTTP_400_BAD_REQUEST
        )
    
    return Response({
        'message': 'Account deleted successfully'
    })

@api_view(['POST'])
def google_login(request):
    """
    Simple login endpoint - NO Firebase required
    Body: { "email": "user@example.com", "name": "User Name" }
    """
    email = request.data.get('email')
    name = request.data.get('name', '')
    
    if not email:
        return Response({'error': 'Email required'}, status=400)
    
    # Create/get user
    user, created = User.objects.get_or_create(
        username=email.split('@')[0],
        defaults={
            'email': email,
            'first_name': name.split()[0] if name else '',
            'last_name': ' '.join(name.split()[1:]) if name else ''
        }
    )
    
    return Response({
        'message': 'Login successful',
        'user': {
            'id': user.id,
            'email': user.email,
            'name': user.get_full_name(),
            'created': created
        }
    })

@api_view(['GET'])
def get_all_doctors(request):
    """
    Get all active doctors
    Endpoint: GET /api/doctors/
    """
    doctors = Doctor.objects.filter(is_active=True).order_by('-rating', 'full_name')
    
    results = []
    for doc in doctors:
        results.append({
            'id': doc.id,
            'name': doc.full_name,
            'email': doc.email,
            'phone': doc.phone_number,
            'profile_picture': doc.profile_picture,
            'specialization': doc.get_specialization_display(),
            'specialization_code': doc.specialization,
            'qualification': doc.qualification,
            'experience_years': doc.experience_years,
            'clinic_name': doc.clinic_name,
            'clinic_address': doc.clinic_address,
            'city': doc.city,
            'state': doc.state,
            'pincode': doc.pincode,
            'consultation_fee': float(doc.consultation_fee),
            'available_days': doc.available_days,
            'timing': doc.timing,
            'rating': float(doc.rating),
            'total_reviews': doc.total_reviews,
            'is_verified': doc.is_verified,
            'bio': doc.bio
        })
    
    return Response({
        'success': True,
        'count': len(results),
        'doctors': results
    })


@api_view(['GET'])
def search_doctors(request):
    """
    Search doctors with multiple filters
    
    Query Parameters:
    - name: Search by doctor name (case-insensitive)
    - city: Filter by city (case-insensitive)
    - specialization: Filter by specialization code
    - min_rating: Minimum rating (0-5)
    - max_fee: Maximum consultation fee
    - min_experience: Minimum years of experience
    - verified: Filter verified doctors (true/false)
    
    Example: /api/doctors/search/?city=Bangalore&min_rating=4.5&max_fee=1000
    """
    
    # Start with all active doctors
    doctors = Doctor.objects.filter(is_active=True)
    
    # Apply filters
    name = request.GET.get('name')
    if name:
        doctors = doctors.filter(full_name__icontains=name)
    
    city = request.GET.get('city')
    if city:
        doctors = doctors.filter(city__iexact=city)
    
    specialization = request.GET.get('specialization')
    if specialization:
        doctors = doctors.filter(specialization=specialization.upper())
    
    min_rating = request.GET.get('min_rating')
    if min_rating:
        try:
            doctors = doctors.filter(rating__gte=float(min_rating))
        except ValueError:
            pass
    
    max_fee = request.GET.get('max_fee')
    if max_fee:
        try:
            doctors = doctors.filter(consultation_fee__lte=float(max_fee))
        except ValueError:
            pass
    
    min_experience = request.GET.get('min_experience')
    if min_experience:
        try:
            doctors = doctors.filter(experience_years__gte=int(min_experience))
        except ValueError:
            pass
    
    verified = request.GET.get('verified')
    if verified and verified.lower() == 'true':
        doctors = doctors.filter(is_verified=True)
    
    # Order by rating (highest first), then by name
    doctors = doctors.order_by('-rating', 'consultation_fee', 'full_name')
    
    # Build response
    results = []
    for doc in doctors:
        results.append({
            'id': doc.id,
            'name': doc.full_name,
            'email': doc.email,
            'phone': doc.phone_number,
            'profile_picture': doc.profile_picture,
            'specialization': doc.get_specialization_display(),
            'specialization_code': doc.specialization,
            'qualification': doc.qualification,
            'experience_years': doc.experience_years,
            'clinic_name': doc.clinic_name,
            'clinic_address': doc.clinic_address,
            'city': doc.city,
            'state': doc.state,
            'pincode': doc.pincode,
            'consultation_fee': float(doc.consultation_fee),
            'available_days': doc.available_days,
            'timing': doc.timing,
            'rating': float(doc.rating),
            'total_reviews': doc.total_reviews,
            'is_verified': doc.is_verified,
            'bio': doc.bio
        })
    
    return Response({
        'success': True,
        'count': len(results),
        'filters_applied': {
            'name': name,
            'city': city,
            'specialization': specialization,
            'min_rating': min_rating,
            'max_fee': max_fee,
            'min_experience': min_experience,
            'verified': verified
        },
        'doctors': results
    })


@api_view(['GET'])
def get_doctor_by_id(request, doctor_id):
    """
    Get single doctor details by ID
    Endpoint: GET /api/doctors/{id}/
    """
    try:
        doctor = Doctor.objects.get(id=doctor_id, is_active=True)
        
        return Response({
            'success': True,
            'doctor': {
                'id': doctor.id,
                'name': doctor.full_name,
                'email': doctor.email,
                'phone': doctor.phone_number,
                'profile_picture': doctor.profile_picture,
                'specialization': doctor.get_specialization_display(),
                'specialization_code': doctor.specialization,
                'qualification': doctor.qualification,
                'experience_years': doctor.experience_years,
                'license_number': doctor.license_number,
                'clinic_name': doctor.clinic_name,
                'clinic_address': doctor.clinic_address,
                'city': doctor.city,
                'state': doctor.state,
                'pincode': doctor.pincode,
                'consultation_fee': float(doctor.consultation_fee),
                'available_days': doctor.available_days,
                'timing': doctor.timing,
                'rating': float(doctor.rating),
                'total_reviews': doctor.total_reviews,
                'is_verified': doctor.is_verified,
                'bio': doctor.bio
            }
        })
        
    except Doctor.DoesNotExist:
        return Response({
            'success': False,
            'error': 'Doctor not found'
        }, status=404)


@api_view(['GET'])
def get_cities(request):
    """
    Get list of unique cities where doctors are available
    Endpoint: GET /api/doctors/cities/
    """
    cities = Doctor.objects.filter(is_active=True).values_list('city', flat=True).distinct().order_by('city')
    
    return Response({
        'success': True,
        'count': len(cities),
        'cities': list(cities)
    })


@api_view(['GET'])
def get_specializations(request):
    """
    Get list of available specializations
    Endpoint: GET /api/doctors/specializations/
    """
    specializations = []
    for code, name in Doctor._meta.get_field('specialization').choices:
        specializations.append({
            'code': code,
            'name': name
        })
    
    return Response({
        'success': True,
        'count': len(specializations),
        'specializations': specializations
    })