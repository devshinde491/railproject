# models.py
from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone
import random
import string

# ────────────────────────────────
#  STATIONS
# ────────────────────────────────
class Station(models.Model):
    name = models.CharField(max_length=100, unique=True)
    code = models.CharField(max_length=10, unique=True)

    def __str__(self):
        return f"{self.name} ({self.code})"


# ────────────────────────────────
#  TRAINS & CLASSES
# ────────────────────────────────
class Train(models.Model):
    TRAIN_TYPES = [
        ('EXPRESS', 'Express'),
        ('SUPERFAST', 'Superfast'),
        ('MAIL', 'Mail'),
    ]

    name = models.CharField(max_length=100)
    train_number = models.CharField(max_length=10, unique=True)
    source = models.ForeignKey(Station, related_name='trains_from', on_delete=models.CASCADE)
    destination = models.ForeignKey(Station, related_name='trains_to', on_delete=models.CASCADE)
    train_type = models.CharField(max_length=20, choices=TRAIN_TYPES)
    runs_on = models.CharField(max_length=100, help_text="e.g. Mon,Tue,Wed")
    departure_time = models.TimeField()
    arrival_time = models.TimeField()

    def __str__(self):
        return f"{self.name} ({self.train_number})"


class TrainClass(models.Model):
    name = models.CharField(max_length=50, unique=True)
    capacity = models.IntegerField(default=50)

    def __str__(self):
        return self.name


class TrainClassAvailability(models.Model):
    train = models.ForeignKey(Train, on_delete=models.CASCADE)
    train_class = models.ForeignKey(TrainClass, on_delete=models.CASCADE)
    total_seats = models.IntegerField(default=50)
    available_seats = models.IntegerField()

    class Meta:
        unique_together = ('train', 'train_class')

    def __str__(self):
        return f"{self.train} - {self.train_class} ({self.available_seats} left)"


# ────────────────────────────────
#  USER PROFILE
# ────────────────────────────────
class UserProfile(models.Model):
    ID_PROOF_TYPES = [
        ('PASSPORT', 'Passport'),
        ('DRIVING_LICENSE', 'Driving License'),
        ('VOTER_ID', 'Voter ID'),
        ('AADHAR', 'Aadhar Card'),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE)
    phone_number = models.CharField(max_length=15)
    address = models.TextField()
    date_of_birth = models.DateField()
    id_proof_type = models.CharField(max_length=20, choices=ID_PROOF_TYPES)
    id_proof_number = models.CharField(max_length=50)

    def __str__(self):
        return f"{self.user.username}'s Profile"


# ────────────────────────────────
#  BOOKINGS
# ────────────────────────────────
class Booking(models.Model):
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('CONFIRMED', 'Confirmed'),
        ('CANCELLED', 'Cancelled'),
        ('WAITLISTED', 'Waitlisted'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE)
    train = models.ForeignKey(Train, on_delete=models.CASCADE)
    train_class = models.ForeignKey(TrainClass, on_delete=models.CASCADE)
    journey_date = models.DateField()
    booking_date = models.DateTimeField(null=True, blank=True)
    num_passengers = models.IntegerField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    contact_email = models.EmailField(default='user@example.com')
    contact_phone = models.CharField(max_length=15, default='0000000000')
    base_fare = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    reservation_charges = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    gst = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    convenience_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    total_fare = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    pnr = models.CharField(max_length=10, unique=True, blank=True)

    def save(self, *args, **kwargs):
        if not self.pnr:
            while True:
                pnr = ''.join(random.choices(string.digits, k=10))
                if not Booking.objects.filter(pnr=pnr).exists():
                    self.pnr = pnr
                    break
        if not self.booking_date:
            self.booking_date = timezone.now()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"PNR: {self.pnr} - {self.user.username}"


# ────────────────────────────────
#  PASSENGERS
# ────────────────────────────────
class Passenger(models.Model):
    GENDER_CHOICES = [('M', 'Male'), ('F', 'Female'), ('O', 'Other')]
    BERTH_PREFERENCES = [
        ('LOWER', 'Lower'), ('MIDDLE', 'Middle'), ('UPPER', 'Upper'),
        ('SIDE_LOWER', 'Side Lower'), ('SIDE_UPPER', 'Side Upper'),
    ]

    booking = models.ForeignKey(Booking, related_name='passengers', on_delete=models.CASCADE)
    name = models.CharField(max_length=100)
    age = models.IntegerField()
    gender = models.CharField(max_length=1, choices=GENDER_CHOICES)
    berth_preference = models.CharField(max_length=20, choices=BERTH_PREFERENCES, blank=True)
    seat_number = models.CharField(max_length=10, blank=True, null=True)
    id_proof_number = models.CharField(max_length=50, default='N/A')
    is_senior_citizen = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.name} ({self.booking.pnr})"


# ────────────────────────────────
#  PAYMENTS
# ────────────────────────────────
class Payment(models.Model):
    PAYMENT_METHODS = [
        ('CREDIT_CARD', 'Credit Card'), ('DEBIT_CARD', 'Debit Card'),
        ('NET_BANKING', 'Net Banking'), ('UPI', 'UPI'),
        ('RAZORPAY', 'Razorpay'), ('STRIPE', 'Stripe'),
    ]

    booking = models.OneToOneField(Booking, on_delete=models.CASCADE)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHODS)
    payment_date = models.DateTimeField(auto_now_add=True)
    transaction_id = models.CharField(max_length=50, unique=True, blank=True)
    status = models.CharField(max_length=20, default='PENDING')

    def save(self, *args, **kwargs):
        if not self.transaction_id:
            self.transaction_id = f"TXN-{''.join(random.choices(string.ascii_uppercase + string.digits, k=10))}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Payment {self.transaction_id} for {self.booking.pnr}"


# ────────────────────────────────
#  USER PROFILE SIGNALS
# ────────────────────────────────
@receiver(post_save, sender=User)
def create_or_save_user_profile(sender, instance, created, **kwargs):
    if created:
        UserProfile.objects.create(
            user=instance,
            phone_number='0000000000',
            address='Not provided',
            date_of_birth='1990-01-01',
            id_proof_type='AADHAR',
            id_proof_number='N/A'
        )
    else:
        try:
            instance.userprofile.save()
        except UserProfile.DoesNotExist:
            UserProfile.objects.create(
                user=instance,
                phone_number='0000000000',
                address='Not provided',
                date_of_birth='1990-01-01',
                id_proof_type='AADHAR',
                id_proof_number='N/A'
            )


# ────────────────────────────────
#  USER.PROFILE SHORTCUT
# ────────────────────────────────
def get_user_profile(user):
    try:
        return user.userprofile
    except UserProfile.DoesNotExist:
        return UserProfile.objects.create(
            user=user,
            phone_number='0000000000',
            address='Not provided',
            date_of_birth='1990-01-01',
            id_proof_type='AADHAR',
            id_proof_number='N/A'
        )

User.add_to_class('profile', property(get_user_profile))
