# views.py
import random
from datetime import datetime

import razorpay
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db.models import Sum, Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from .forms import BookingForm, PassengerFormSet, TrainSearchForm, UserRegistrationForm
from .models import Booking, Payment, Train, TrainClassAvailability

# Initialize Razorpay client
razorpay_client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))


def base(request):
    return render(request, 'railapp/base.html')
# ---------- Basic Pages ----------
def home(request):
    return render(request, 'base.html')


@login_required
def user_dashboard(request):
    today = timezone.now().date()
    bookings = Booking.objects.filter(user=request.user).select_related('train', 'train_class').order_by('-booking_date')

    context = {
        'upcoming_bookings': bookings.filter(journey_date__gte=today, status='CONFIRMED'),
        'past_bookings': bookings.filter(Q(journey_date__lt=today) | Q(status='CANCELLED')),
        'total_spent': bookings.filter(status='CONFIRMED').aggregate(total=Sum('total_fare'))['total_fare__sum'] or 0,
        'reward_points': 0,
        'today': today,
    }
    return render(request, 'user_dashboard.html', context)


# ---------- Auth ----------
def register(request):
    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            # Save extra profile fields
            profile = user.userprofile
            profile.phone_number = form.cleaned_data['phone_number']
            profile.address = form.cleaned_data['address']
            profile.date_of_birth = form.cleaned_data['date_of_birth']
            profile.id_proof_type = form.cleaned_data['id_proof_type']
            profile.id_proof_number = form.cleaned_data['id_proof_number']
            profile.save()

            messages.success(request, 'Registration successful!')
            login(request, user)
            return redirect('user_dashboard')
    else:
        form = UserRegistrationForm()
    return render(request, 'registration/register.html', {'form': form})


def login_views(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            messages.success(request, 'Login successful!')
            return redirect('user_dashboard')
        messages.error(request, 'Invalid username or password')
    return render(request, 'login.html')


def user_logout(request):
    logout(request)
    messages.success(request, 'You have been logged out successfully!')
    return redirect('home')


# ---------- Train Search ----------
def search_trains(request):
    trains = []
    form = TrainSearchForm(request.POST or None)

    if request.method == 'POST' and form.is_valid():
        src = form.cleaned_data['source']
        dest = form.cleaned_data['destination']
        date = form.cleaned_data['date']
        train_type = form.cleaned_data.get('train_type')

        day_abbr = date.strftime('%a')[:3]

        qs = Train.objects.filter(source=src, destination=dest, runs_on__contains=day_abbr)
        if train_type:
            qs = qs.filter(train_type=train_type)

        # Only include trains with available seats
        trains = [t for t in qs if t.trainclassavailability_set.filter(available_seats__gt=0).exists()]

        request.session['search'] = {
            'source_id': src.id,
            'destination_id': dest.id,
            'date': date.isoformat()
        }

    return render(request, 'search_trains.html', {'form': form, 'trains': trains})


# ---------- Booking ----------
@login_required
def book_ticket(request, train_id):
    train = get_object_or_404(Train, id=train_id)
    search = request.session.get('search', {})
    journey_date_str = search.get('date')
    journey_date = datetime.fromisoformat(journey_date_str).date() if journey_date_str else timezone.now().date()

    if request.method == 'POST':
        booking_form = BookingForm(request.POST, train=train)
        passenger_formset = PassengerFormSet(request.POST, prefix='passengers')

        if booking_form.is_valid() and passenger_formset.is_valid():
            train_class = booking_form.cleaned_data['train_class']
            num_passengers = booking_form.cleaned_data['num_passengers']

            avail = get_object_or_404(TrainClassAvailability, train=train, train_class=train_class)
            if avail.available_seats < num_passengers:
                messages.error(request, f'Only {avail.available_seats} seats available in {train_class.name}')
                return redirect('book_ticket', train_id=train.id)

            # Contact info
            contact_email = request.POST.get('contact_email', request.user.email)
            contact_phone = request.POST.get('contact_phone') or getattr(request.user.profile, 'phone_number', '')

            # Calculate fare
            base = train.calculate_fare(train_class) * num_passengers
            reservation = 20 * num_passengers
            gst_amount = (base + reservation) * 0.05
            total = base + reservation + gst_amount + 30

            booking = Booking.objects.create(
                user=request.user,
                train=train,
                train_class=train_class,
                journey_date=booking_form.cleaned_data['journey_date'],
                num_passengers=num_passengers,
                status='PENDING',
                contact_email=contact_email,
                contact_phone=contact_phone,
                base_fare=base,
                reservation_charges=reservation,
                gst=gst_amount,
                convenience_fee=30,
                total_fare=total
            )

            # Save passengers
            for form in passenger_formset:
                if form.cleaned_data and not form.cleaned_data.get('DELETE'):
                    passenger = form.save(commit=False)
                    passenger.booking = booking
                    passenger.save()

            # Reduce seats
            avail.available_seats -= num_passengers
            avail.save()

            return redirect('payment', booking_id=booking.id)

    else:
        booking_form = BookingForm(initial={'journey_date': journey_date, 'num_passengers': 1}, train=train)
        passenger_formset = PassengerFormSet(prefix='passengers')

    class_availability = TrainClassAvailability.objects.filter(train=train, available_seats__gt=0).select_related('train_class')

    return render(request, 'book_ticket.html', {
        'train': train,
        'booking_form': booking_form,
        'passenger_formset': passenger_formset,
        'class_availability': class_availability,
    })


# ---------- Payment ----------
@login_required
def payment(request, booking_id):
    booking = get_object_or_404(Booking, id=booking_id, user=request.user, status='PENDING')
    return render(request, 'payment.html', {'booking': booking})


@login_required
def create_razorpay_order(request, booking_id):
    booking = get_object_or_404(Booking, id=booking_id, user=request.user)
    try:
        order = razorpay_client.order.create({
            'amount': int(booking.total_fare * 100),
            'currency': 'INR',
            'receipt': str(booking.pnr),
        })
        return JsonResponse({
            'success': True,
            'order_id': order['id'],
            'amount': order['amount'],
            'key_id': settings.RAZORPAY_KEY_ID,
            'booking_id': booking.id,
            'customer_name': request.user.get_full_name() or request.user.username,
            'customer_email': request.user.email,
            'customer_phone': getattr(request.user.profile, 'phone_number', ''),
        })
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})


@csrf_exempt
@login_required
def verify_razorpay_payment(request, booking_id):
    booking = get_object_or_404(Booking, id=booking_id, user=request.user)

    if request.method == 'POST':
        payment_id = request.POST.get('razorpay_payment_id')
        order_id = request.POST.get('razorpay_order_id')
        signature = request.POST.get('razorpay_signature')

        try:
            razorpay_client.utility.verify_payment_signature({
                'razorpay_order_id': order_id,
                'razorpay_payment_id': payment_id,
                'razorpay_signature': signature
            })

            Payment.objects.create(
                booking=booking,
                amount=booking.total_fare,
                payment_method='RAZORPAY',
                transaction_id=payment_id,
                status='COMPLETED'
            )

            booking.status = 'CONFIRMED'
            booking.save()

            # Assign seats
            seat_base = random.randint(1, 60)
            for i, passenger in enumerate(booking.passengers.all()):
                if not passenger.seat_number:
                    passenger.seat_number = f"{chr(65 + (i % 6))}{seat_base + (i // 6)}"
                    passenger.save()

            messages.success(request, f'Payment successful! Your PNR: {booking.pnr}')
            return redirect('booking_confirmation', pnr=booking.pnr)

        except razorpay.errors.SignatureVerificationError:
            messages.error(request, 'Payment verification failed. Please try again.')
        except Exception as e:
            messages.error(request, f'Error: {str(e)}')

    return redirect('payment', booking_id=booking.id)


# ---------- Post-Booking ----------
@login_required
def booking_confirmation(request, pnr):
    booking = get_object_or_404(Booking, pnr=pnr, user=request.user)
    return render(request, 'booking_confirmation.html', {'booking': booking})


@login_required
def cancel_booking(request, booking_id):
    booking = get_object_or_404(Booking, id=booking_id, user=request.user)

    if booking.status == 'CANCELLED':
        messages.warning(request, 'Booking already cancelled.')
        return redirect('user_dashboard')

    if booking.journey_date <= timezone.now().date():
        messages.error(request, 'Cannot cancel past or today\'s journey.')
        return redirect('user_dashboard')

    if request.method == 'POST':
        booking.status = 'CANCELLED'
        booking.save()

        if hasattr(booking, 'payment'):
            booking.payment.status = 'REFUNDED'
            booking.payment.save()

        avail = TrainClassAvailability.objects.get(train=booking.train, train_class=booking.train_class)
        avail.available_seats += booking.num_passengers
        avail.save()

        messages.success(request, f'Booking {booking.pnr} cancelled successfully.')
        return redirect('user_dashboard')

    return render(request, 'cancel_booking.html', {'booking': booking})


def pnr_status(request):
    booking = None
    if request.method == 'POST':
        pnr = request.POST.get('pnr')
        booking = Booking.objects.filter(pnr=pnr).first()
        if not booking:
            messages.error(request, 'PNR not found.')
    return render(request, 'pnr_status.html', {'booking': booking})


# ---------- Invoice ----------
@login_required
def download_invoice(request, booking_id):
    booking = get_object_or_404(Booking, id=booking_id, user=request.user)
    passengers = booking.passengers.all()

    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="Ticket_{booking.pnr}.pdf"'

    p = canvas.Canvas(response, pagesize=A4)
    width, height = A4

    p.setFont("Helvetica-Bold", 18)
    p.drawCentredString(width / 2, height - 100, "INDIAN RAILWAYS TICKET")

    y = height - 150
    p.setFont("Helvetica", 12)
    p.drawString(50, y, f"PNR: {booking.pnr}")
    y -= 25
    p.drawString(50, y, f"Train: {booking.train.name} ({booking.train.train_number})")
    y -= 25
    p.drawString(50, y, f"From: {booking.train.source} → To: {booking.train.destination}")
    y -= 25
    p.drawString(50, y, f"Journey Date: {booking.journey_date}")
    y -= 25
    p.drawString(50, y, f"Class: {booking.train_class.name}")
    y -= 40

    p.drawString(50, y, "Passengers:")
    y -= 25
    for pax in passengers:
        seat = pax.seat_number or "Not assigned"
        p.drawString(70, y, f"• {pax.name}, Age: {pax.age}, Seat: {seat}")
        y -= 20

    y -= 40
    p.setFont("Helvetica-Bold", 14)
    p.drawString(50, y, f"Total Fare: ₹{booking.total_fare:.2f}")

    p.showPage()
    p.save()
    return response


# ---------- Admin ----------
@login_required
def admin_dashboard(request):
    if not request.user.is_staff:
        messages.error(request, 'Access denied.')
        return redirect('home')

    total_bookings = Booking.objects.count()
    total_revenue = Booking.objects.filter(status='CONFIRMED').aggregate(total=Sum('total_fare'))['total'] or 0
    total_users = User.objects.count()

    return render(request, 'admin_dashboard.html', {
        'total_bookings': total_bookings,
        'total_revenue': total_revenue,
        'total_users': total_users,
    })
#def create_payment(request):
    # your logic here
    return render(request, 'railapp/create_payment.html')
