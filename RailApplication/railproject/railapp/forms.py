# forms.py
from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from datetime import date
from .models import UserProfile, Passenger, Train, TrainClass, Station


# ────────────────────── Registration Form (FULLY VALIDATED) ──────────────────────
class UserRegistrationForm(UserCreationForm):
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'you@example.com'})
    )
    first_name = forms.CharField(
        max_length=30, required=True,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'First Name'})
    )
    last_name = forms.CharField(
        max_length=True,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Last Name'})
    )
    phone_number = forms.CharField(
        max_length=15, required=True,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '10-digit mobile number'})
    )
    address = forms.CharField(
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Full address'}),
        required=True
    )
    date_of_birth = forms.DateField(
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
        required=True
    )
    id_proof_type = forms.ChoiceField(
        choices=UserProfile.ID_PROOF_TYPES,
        widget=forms.Select(attrs={'class': 'form-select'}),
        required=True
    )
    id_proof_number = forms.CharField(
        max_length=50, required=True,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. AB1234567 or 123456789012'})
    )

    class Meta:
        model = User
        fields = [
            'username', 'email', 'first_name', 'last_name',
            'password1', 'password2', 'phone_number', 'address',
            'date_of_birth', 'id_proof_type', 'id_proof_number'
        ]
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Choose a username'}),
        }

    # ───── ALL VALIDATIONS (you wanted) ─────
    def clean_username(self):
        username = self.cleaned_data['username']
        if not username.isalnum():
            raise ValidationError("Username can only contain letters and numbers.")
        return username

    def clean_first_name(self):
        name = self.cleaned_data['first_name']
        if not name.replace(" ", "").isalpha():
            raise ValidationError("First name should contain only letters.")
        return name

    def clean_last_name(self):
        name = self.cleaned_data['last_name']
        if not name.replace(" ", "").isalpha():
            raise ValidationError("Last name should contain only letters.")
        return name

    def clean_phone_number(self):
        phone = self.cleaned_data['phone_number']
        if not phone.isdigit() or len(phone) != 10:
            raise ValidationError("Enter a valid 10-digit phone number.")
        return phone

    def clean_password2(self):
        p1 = self.cleaned_data.get('password1')
        p2 = self.cleaned_data.get('password2')
        if p1 and p2 and p1 != p2:
            raise ValidationError("Passwords do not match.")
        if p1 and len(p1) < 8:
            raise ValidationError("Password must be at least 8 characters.")
        if p1 and not any(c.isdigit() for c in p1):
            raise ValidationError("Password must contain at least one number.")
        if p1 and not any(c.isalpha() for c in p1):
            raise ValidationError("Password must contain at least one letter.")
        return p2

    def clean_date_of_birth(self):
        dob = self.cleaned_data['date_of_birth']
        age = (date.today() - dob).days // 365
        if age < 18:
            raise ValidationError("You must be 18+ years old to register.")
        if dob > date.today():
            raise ValidationError("Date of birth cannot be in the future.")
        return dob

    def clean_id_proof_number(self):
        num = self.cleaned_data['id_proof_number']
        typ = self.cleaned_data.get('id_proof_type')

        if typ == 'AADHAR' and (not num.isdigit() or len(num) != 12):
            raise ValidationError("Aadhar must be exactly 12 digits.")
        if typ in ['PASSPORT', 'DRIVING_LICENSE', 'VOTER_ID'] and not num.isalnum():
            raise ValidationError(f"{typ.replace('_', ' ')} number must be alphanumeric.")
        return num


# ────────────────────── Other Forms (Cleaned) ──────────────────────
class TrainSearchForm(forms.Form):
    source = forms.ModelChoiceField(
        queryset=Station.objects.all().order_by('name'),
        empty_label="From Station",
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    destination = forms.ModelChoiceField(
        queryset=Station.objects.all().order_by('name'),
        empty_label="To Station",
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    date = forms.DateField(
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'})
    )
    train_type = forms.ChoiceField(
        choices=[('', 'Any Type')] + Train.TRAIN_TYPES,
        required=False,
        widget=forms.Select(attrs={'class': 'form-select'})
    )

    # In forms.py → TrainSearchForm
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        today = date.today().isoformat()
        self.fields['date'].widget.attrs.update({'min': today, 'class': 'form-control form-control-lg'})
        self.fields['source'].empty_label = "From Station"
        self.fields['destination'].empty_label = "To Station"


class BookingForm(forms.Form):
    journey_date = forms.DateField(widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}))
    train_class = forms.ModelChoiceField(queryset=TrainClass.objects.none(), empty_label="Select Class")
    num_passengers = forms.IntegerField(min_value=1, max_value=6, initial=1,
                                        widget=forms.NumberInput(attrs={'class': 'form-control'}))

    def __init__(self, *args, **kwargs):
        train = kwargs.pop('train', None)
        super().__init__(*args, **kwargs)
        if train:
            self.fields['train_class'].queryset = TrainClass.objects.filter(
                trainclassavailability__train=train,
                trainclassavailability__available_seats__gt=0
            ).distinct()


class PassengerForm(forms.ModelForm):
    class Meta:
        model = Passenger
        fields = ['name', 'age', 'gender', 'berth_preference']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'age': forms.NumberInput(attrs={'class': 'form-control', 'min': 1, 'max': 120}),
            'gender': forms.Select(attrs={'class': 'form-select'}),
            'berth_preference': forms.Select(attrs={'class': 'form-select'}),
        }

PassengerFormSet = forms.formset_factory(PassengerForm, extra=1, max_num=6, can_delete=True)