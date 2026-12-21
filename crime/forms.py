import math

from django import forms
from django.contrib.auth.hashers import check_password, make_password
from django.utils import timezone

from .models import Crime

# password is NOT in Meta.fields on purpose because binding a pbkdf2 hash to a form field is asking for trouble
CRIME_FORM_FIELDS = ['headline', 'date', 'location', 'lat', 'lng', 'zoom', 'details', 'author']

# Bounding box covering Peninsular Malaysia, Sarawak, and Sabah.
MALAYSIA_LAT_MIN = 0.8
MALAYSIA_LAT_MAX = 7.5
MALAYSIA_LNG_MIN = 99.5
MALAYSIA_LNG_MAX = 119.5
ZOOM_MIN = 0
ZOOM_MAX = 18

ACCEPTED_DATE_FORMATS = ['%Y-%m-%d', '%d %b %Y', '%d %B %Y', '%m/%d/%Y', '%d/%m/%Y']
MISSING_MAP_ERROR = 'Please mark the location of the crime on the map.'


# 2009 literally accepted lat=999 zoom=-5 crimes from 2036 and let lat=nan pass form validation just to explode with a sqlite IntegrityError 500
class _CrimeBaseForm(forms.ModelForm):
    date = forms.DateField(input_formats=ACCEPTED_DATE_FORMATS)
    lat = forms.FloatField(widget=forms.HiddenInput())
    lng = forms.FloatField(widget=forms.HiddenInput())
    zoom = forms.IntegerField(widget=forms.HiddenInput())

    class Meta:
        model = Crime
        fields = CRIME_FORM_FIELDS

    def clean_lat(self):
        lat = self.cleaned_data['lat']
        if not math.isfinite(lat):
            raise forms.ValidationError(MISSING_MAP_ERROR)
        if not (MALAYSIA_LAT_MIN <= lat <= MALAYSIA_LAT_MAX):
            raise forms.ValidationError(
                f'Latitude must be within Malaysia ({MALAYSIA_LAT_MIN} to {MALAYSIA_LAT_MAX}).'
            )
        return lat

    def clean_lng(self):
        lng = self.cleaned_data['lng']
        if not math.isfinite(lng):
            raise forms.ValidationError(MISSING_MAP_ERROR)
        if not (MALAYSIA_LNG_MIN <= lng <= MALAYSIA_LNG_MAX):
            raise forms.ValidationError(
                f'Longitude must be within Malaysia ({MALAYSIA_LNG_MIN} to {MALAYSIA_LNG_MAX}).'
            )
        return lng

    def clean_zoom(self):
        zoom = self.cleaned_data['zoom']
        if not (ZOOM_MIN <= zoom <= ZOOM_MAX):
            raise forms.ValidationError(f'Zoom level must be between {ZOOM_MIN} and {ZOOM_MAX}.')
        return zoom

    def clean_date(self):
        crime_date = self.cleaned_data['date']
        if crime_date > timezone.localdate():
            raise forms.ValidationError('The crime date cannot be in the future.')
        return crime_date

    def map_error_messages(self):
        messages = []
        for field_name in ('lat', 'lng', 'zoom'):
            for error in self.errors.get(field_name, ()):
                if error not in ('This field is required.', MISSING_MAP_ERROR) and error not in messages:
                    messages.append(error)
        return messages


class CrimeCreateForm(_CrimeBaseForm):
    """Form for reporting a new crime."""

    password = forms.CharField(max_length=20, widget=forms.PasswordInput())
    password2 = forms.CharField(max_length=20, widget=forms.PasswordInput())

    def clean_password2(self):
        password = self.cleaned_data.get('password')
        password2 = self.cleaned_data.get('password2')
        if password and password != password2:
            raise forms.ValidationError('The passwords do not match.')
        return password2

    def save(self, commit=True):
        crime = super().save(commit=False)
        crime.password = make_password(self.cleaned_data['password'])
        if commit:
            crime.save()
        return crime


class CrimeUpdateForm(_CrimeBaseForm):
    """Form for editing an existing report; requires the report's edit password."""

    password = forms.CharField(max_length=20, widget=forms.PasswordInput())

    def clean_password(self):
        # 2009 literally did password != self.instance.password in plain text what the hell is this
        password = self.cleaned_data.get('password')
        if not check_password(password, self.instance.password):
            raise forms.ValidationError('The password is incorrect.')
        return password
