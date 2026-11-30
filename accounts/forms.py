from django import forms
from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator

from .models import AnimalReport, User


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class RegistrationForm(forms.ModelForm):
    password = forms.CharField(min_length=8, widget=forms.PasswordInput)
    confirm_password = forms.CharField(min_length=8, widget=forms.PasswordInput)

    class Meta:
        model = User
        fields = ('full_name', 'email', 'contact_number')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault('class', 'form-control')

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('An account with this email address already exists.')
        return email

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get('password')
        confirm_password = cleaned_data.get('confirm_password')
        if password and confirm_password and password != confirm_password:
            self.add_error('confirm_password', 'Passwords do not match.')
        if password:
            try:
                password_validation.validate_password(password)
            except ValidationError as error:
                self.add_error('password', error)
        return cleaned_data

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        user.role = User.Role.COMMUNITY
        user.set_password(self.cleaned_data['password'])
        if commit:
            user.save()
        return user


class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ('full_name', 'email', 'contact_number')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault('class', 'form-control')

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError('An account with this email address already exists.')
        return email


class AnimalReportForm(forms.ModelForm):
    photos = forms.FileField(
        required=False,
        label='Animal photos',
        validators=[FileExtensionValidator(['jpg', 'jpeg', 'png', 'webp'])],
        widget=MultipleFileInput(attrs={
            'class': 'form-control',
            'multiple': True,
            'accept': 'image/jpeg,image/png,image/webp',
        }),
    )
    remove_photo_ids = forms.CharField(required=False, widget=forms.HiddenInput())

    class Meta:
        model = AnimalReport
        fields = (
            'category',
            'breed',
            'animal_condition',
            'description',
            'barangay',
            'location_detail',
        )
        widgets = {
            'category': forms.Select(attrs={'class': 'form-control'}),
            'breed': forms.TextInput(attrs={'class': 'form-control'}),
            'animal_condition': forms.Select(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 5}),
            'barangay': forms.Select(attrs={'class': 'form-control'}),
            'location_detail': forms.TextInput(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, uploaded_files=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.uploaded_files = uploaded_files or []

    def clean_photos(self):
        for upload in self.uploaded_files:
            extension = upload.name.rsplit('.', 1)[-1].lower()
            if extension not in {'jpg', 'jpeg', 'png', 'webp'}:
                raise forms.ValidationError(
                    f'{upload.name} has an unsupported image format.'
                )
            if upload.content_type not in {
                'image/jpeg',
                'image/png',
                'image/webp',
            }:
                raise forms.ValidationError(
                    f'{upload.name} is not a valid JPEG, PNG, or WebP image.'
                )
            if upload.size > 5 * 1024 * 1024:
                raise forms.ValidationError(
                    f'{upload.name} exceeds the 5 MB maximum file size.'
                )
        return None

    def clean(self):
        cleaned_data = super().clean()
        existing_count = 0
        if self.instance and self.instance.pk:
            existing_count = self.instance.photos.count()
            removed_ids = [
                value
                for value in cleaned_data.get('remove_photo_ids', '').split(',')
                if value
            ]
            removed_owned_count = self.instance.photos.filter(
                pk__in=removed_ids
            ).count()
            existing_count -= removed_owned_count

        final_photo_count = existing_count + len(self.uploaded_files)
        if self.instance and not self.instance.pk and not self.uploaded_files:
            self.add_error('photos', 'At least one animal photo is required.')
        elif not self.instance.pk and not self.uploaded_files:
            self.add_error('photos', 'At least one animal photo is required.')
        if final_photo_count > 5:
            self.add_error(
                'photos',
                'A report can have at most five animal photos.',
            )
        if self.instance and self.instance.pk and final_photo_count < 1:
            self.add_error(
                'photos',
                'A report must keep at least one animal photo.',
            )
        return cleaned_data
