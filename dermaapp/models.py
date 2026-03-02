# dermaapp/models.py

from django.db import models
from django.contrib.auth.models import User


class Doctor(models.Model):
    """Dermatologist/Doctor profile"""
    
    # Basic Information
    full_name = models.CharField(max_length=200)
    email = models.EmailField(unique=True)
    phone_number = models.CharField(max_length=15)
    profile_picture = models.URLField(blank=True, null=True)
    
    # Professional Details
    specialization = models.CharField(
        max_length=100,
        choices=[
            ('DERMATOLOGIST', 'Dermatologist'),
            ('COSMETIC_DERMATOLOGIST', 'Cosmetic Dermatologist'),
            ('PEDIATRIC_DERMATOLOGIST', 'Pediatric Dermatologist'),
            ('DERMATOPATHOLOGIST', 'Dermatopathologist'),
            ('GENERAL_PRACTITIONER', 'General Practitioner'),
        ],
        default='DERMATOLOGIST'
    )
    qualification = models.CharField(max_length=200, help_text="E.g., MBBS, MD Dermatology")
    experience_years = models.IntegerField(default=0)
    license_number = models.CharField(max_length=100, unique=True)
    
    # Practice Information
    clinic_name = models.CharField(max_length=200)
    clinic_address = models.TextField()
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    pincode = models.CharField(max_length=10)
    
    # Availability
    consultation_fee = models.DecimalField(max_digits=10, decimal_places=2)
    available_days = models.CharField(
        max_length=200,
        help_text="E.g., Mon-Fri, Weekends",
        default="Mon-Fri"
    )
    timing = models.CharField(
        max_length=100,
        help_text="E.g., 9:00 AM - 5:00 PM",
        default="9:00 AM - 5:00 PM"
    )
    
    # Ratings & Status
    rating = models.DecimalField(max_digits=3, decimal_places=2, default=0.00)
    total_reviews = models.IntegerField(default=0)
    is_verified = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    
    # Metadata
    bio = models.TextField(blank=True, help_text="Doctor's biography/about")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-rating', 'full_name']
        indexes = [
            models.Index(fields=['city', 'specialization']),
            models.Index(fields=['full_name']),
        ]
    
    def __str__(self):
        return f"Dr. {self.full_name} - {self.specialization}"


class DoctorReview(models.Model):
    """Patient reviews for doctors"""
    doctor = models.ForeignKey(Doctor, on_delete=models.CASCADE, related_name='reviews')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    rating = models.IntegerField(choices=[(i, i) for i in range(1, 6)])  # 1-5 stars
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
        unique_together = ['doctor', 'user']  # One review per user per doctor
    
    def __str__(self):
        return f"{self.user.email} → Dr. {self.doctor.full_name} ({self.rating}⭐)"


class Patient(models.Model):
    """Patient profile - linked to Firebase user"""
    firebase_uid = models.CharField(max_length=128, unique=True, primary_key=True)
    email = models.EmailField(unique=True)
    full_name = models.CharField(max_length=200)
    phone_number = models.CharField(max_length=15)
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(
        max_length=10,
        choices=[
            ('MALE', 'Male'),
            ('FEMALE', 'Female'),
            ('OTHER', 'Other'),
        ],
        blank=True
    )
    profile_picture = models.URLField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"{self.full_name} ({self.email})"


class Appointment(models.Model):
    """Scheduled video/call consultations with doctors"""
    
    STATUS_CHOICES = [
        ('PENDING', 'Pending Confirmation'),
        ('CONFIRMED', 'Confirmed'),
        ('IN_PROGRESS', 'In Progress'),
        ('COMPLETED', 'Completed'),
        ('CANCELLED', 'Cancelled'),
        ('NO_SHOW', 'No Show'),
    ]
    
    PAYMENT_STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('PAID', 'Paid'),
        ('FAILED', 'Failed'),
        ('REFUNDED', 'Refunded'),
    ]
    
    # Relationships
    doctor = models.ForeignKey(Doctor, on_delete=models.CASCADE, related_name='appointments')
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='appointments')
    
    # Appointment Schedule
    appointment_date = models.DateField()
    appointment_time = models.TimeField()
    duration_minutes = models.IntegerField(default=30, help_text="Duration in minutes")
    
    # Consultation Details
    chief_complaint = models.TextField(help_text="Patient's main concern/symptoms")
    notes = models.TextField(blank=True, help_text="Additional notes from patient")
    doctor_notes = models.TextField(blank=True, help_text="Doctor's notes after consultation")
    prescription = models.TextField(blank=True, help_text="Prescription/treatment plan")
    
    # Payment Information
    consultation_fee = models.DecimalField(max_digits=10, decimal_places=2)
    payment_status = models.CharField(
        max_length=20,
        choices=PAYMENT_STATUS_CHOICES,
        default='PENDING'
    )
    payment_id = models.CharField(max_length=200, blank=True, null=True, help_text="Razorpay/Payment gateway ID")
    
    # Call/Meeting Details
    meeting_link = models.URLField(blank=True, null=True, help_text="Video call link (Zoom/Google Meet)")
    meeting_id = models.CharField(max_length=200, blank=True, null=True)
    
    # Status & Tracking
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    
    # Cancellation
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancelled_by = models.CharField(
        max_length=10,
        choices=[('PATIENT', 'Patient'), ('DOCTOR', 'Doctor'), ('ADMIN', 'Admin')],
        blank=True
    )
    cancellation_reason = models.TextField(blank=True)
    
    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-appointment_date', '-appointment_time']
        indexes = [
            models.Index(fields=['doctor', 'appointment_date', 'status']),
            models.Index(fields=['patient', 'status']),
            models.Index(fields=['appointment_date', 'appointment_time']),
            models.Index(fields=['status']),
        ]
        # Prevent double booking for same doctor at same time
        unique_together = ['doctor', 'appointment_date', 'appointment_time']
    
    def __str__(self):
        return f"{self.patient.full_name} → Dr. {self.doctor.full_name} | {self.appointment_date} {self.appointment_time}"