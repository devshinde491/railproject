# admin.py
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import User
from .models import (
    Station, Train, UserProfile, Booking,
    Passenger, TrainClass, TrainClassAvailability
)

# ===================================================================
# 1. USER + USERPROFILE – SHOW AS ONE (THIS IS WHAT YOU WANTED)
# ===================================================================

# Inline: Show UserProfile inside the User edit page
class UserProfileInline(admin.StackedInline):
    model = UserProfile
    can_delete = False
    verbose_name_plural = "Profile Details"
    fields = ('phone_number', 'address', 'date_of_birth', 'id_proof_type', 'id_proof_number')

# Extend default User admin to include profile inline
class UserAdmin(BaseUserAdmin):
    list_display = ('username', 'email', 'first_name', 'last_name', 'is_staff', 'date_joined')
    list_filter = ('is_staff', 'is_superuser', 'is_active', 'groups')
    search_fields = ('username', 'email', 'first_name', 'last_name')
    inlines = [UserProfileInline]

# Unregister default User and re-register with profile
admin.site.unregister(User)
admin.site.register(User, UserAdmin)

# Optional: Completely hide separate "User profiles" from sidebar
# Remove this line if you ever want it back



# ===================================================================
# 2. YOUR BEAUTIFUL CUSTOM MODELS (unchanged + improved)
# ===================================================================

@admin.register(Station)
class StationAdmin(admin.ModelAdmin):
    list_display = ('name', 'code')
    search_fields = ('name', 'code')
    ordering = ('name',)


@admin.register(TrainClass)
class TrainClassAdmin(admin.ModelAdmin):
    list_display = ('name', 'capacity')
    search_fields = ('name',)


class TrainClassAvailabilityInline(admin.TabularInline):
    model = TrainClassAvailability
    extra = 1
    autocomplete_fields = ['train_class']


@admin.register(Train)
class TrainAdmin(admin.ModelAdmin):
    list_display = ('train_number', 'name', 'train_type', 'source', 'destination', 'departure_time', 'arrival_time')
    list_filter = ('train_type', 'source', 'destination')
    search_fields = ('train_number', 'name', 'source__name', 'destination__name')
    inlines = [TrainClassAvailabilityInline]
    autocomplete_fields = ['source', 'destination']


@admin.register(TrainClassAvailability)
class TrainClassAvailabilityAdmin(admin.ModelAdmin):
    list_display = ('train', 'train_class', 'total_seats', 'available_seats')
    list_filter = ('train_class',)
    search_fields = ('train__train_number', 'train__name')


class PassengerInline(admin.TabularInline):
    model = Passenger
    extra = 1
    fields = ('name', 'age', 'gender', 'berth_preference', 'is_senior_citizen')


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ('pnr', 'user', 'train', 'train_class', 'journey_date', 'num_passengers', 'status', 'total_fare')
    list_filter = ('status', 'journey_date', 'train__source', 'train__destination')
    search_fields = ('pnr', 'user__username', 'user__email', 'train__train_number')
    readonly_fields = ('pnr', 'booking_date', 'total_fare')
    inlines = [PassengerInline]
    date_hierarchy = 'journey_date'


@admin.register(Passenger)
class PassengerAdmin(admin.ModelAdmin):
    list_display = ('name', 'booking', 'age', 'gender', 'seat_number')
    search_fields = ('name', 'booking__pnr')
    list_filter = ('gender', 'berth_preference')