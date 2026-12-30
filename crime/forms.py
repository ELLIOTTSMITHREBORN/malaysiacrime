from django import forms
from django.contrib.auth.hashers import check_password, make_password

from .models import Crime

# password is NOT in Meta.fields on purpose because binding a pbkdf2 hash to a form field is asking for trouble
CRIME_FORM_FIELDS = ['headline', 'date', 'location', 'lat', 'lng', 'zoom', 'details', 'author']


class CrimeCreateForm(forms.ModelForm):
    """Form for reporting a new crime."""

    lat = forms.FloatField(widget=forms.HiddenInput())
    lng = forms.FloatField(widget=forms.HiddenInput())
    zoom = forms.IntegerField(widget=forms.HiddenInput())
    password = forms.CharField(max_length=20, widget=forms.PasswordInput())
    password2 = forms.CharField(max_length=20, widget=forms.PasswordInput())

    class Meta:
        model = Crime
        fields = CRIME_FORM_FIELDS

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


class CrimeUpdateForm(forms.ModelForm):
    """Form for editing an existing report; requires the report's edit password."""

    lat = forms.FloatField(widget=forms.HiddenInput())
    lng = forms.FloatField(widget=forms.HiddenInput())
    zoom = forms.IntegerField(widget=forms.HiddenInput())
    password = forms.CharField(max_length=20, widget=forms.PasswordInput())

    class Meta:
        model = Crime
        fields = CRIME_FORM_FIELDS

    def clean_password(self):
        # 2009 literally did password != self.instance.password in plain text what the hell is this
        password = self.cleaned_data.get('password')
        if not check_password(password, self.instance.password):
            raise forms.ValidationError('The password is incorrect.')
        return password
