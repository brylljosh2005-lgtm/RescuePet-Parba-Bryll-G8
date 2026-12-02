from django import forms
from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from PIL import Image, UnidentifiedImageError

from .models import AnimalCategory, AnimalReport, Barangay, User


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class RegistrationForm(forms.ModelForm):
    full_name = forms.CharField(min_length=2, max_length=150)
    contact_number = forms.CharField(required=False, max_length=30)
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

    def clean_full_name(self):
        return self.cleaned_data['full_name'].strip()

    def clean_contact_number(self):
        return self.cleaned_data['contact_number'].strip()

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
    full_name = forms.CharField(min_length=2, max_length=150)
    contact_number = forms.CharField(required=False, max_length=30)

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

    def clean_full_name(self):
        return self.cleaned_data['full_name'].strip()

    def clean_contact_number(self):
        return self.cleaned_data['contact_number'].strip()


class AnimalReportForm(forms.ModelForm):
    breed = forms.CharField(required=False, min_length=2, max_length=50)
    description = forms.CharField(
        min_length=10,
        max_length=2000,
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 5}),
    )
    location_detail = forms.CharField(min_length=5, max_length=200)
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
    remove_photo_ids = forms.CharField(
        required=False,
        max_length=100,
        widget=forms.HiddenInput(),
    )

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
        self.fields['category'].queryset = AnimalCategory.objects.order_by('name')
        self.fields['barangay'].queryset = Barangay.objects.order_by('name')
        for field in self.fields.values():
            field.widget.attrs.setdefault('class', 'form-control')

    def clean_photos(self):
        allowed_formats = {
            'jpg': 'JPEG',
            'jpeg': 'JPEG',
            'png': 'PNG',
            'webp': 'WEBP',
        }
        for upload in self.uploaded_files:
            extension = upload.name.rsplit('.', 1)[-1].lower()
            if extension not in allowed_formats:
                raise forms.ValidationError(
                    f'{upload.name} has an unsupported image format.'
                )
            if upload.size > 5 * 1024 * 1024:
                raise forms.ValidationError(
                    f'{upload.name} exceeds the 5 MB maximum file size.'
                )
            detected_format = None
            try:
                upload.seek(0)
                with Image.open(upload) as image:
                    detected_format = image.format
                    image.verify()
            except (
                Image.DecompressionBombError,
                OSError,
                UnidentifiedImageError,
            ) as error:
                raise forms.ValidationError(
                    f'{upload.name} is not a valid JPEG, PNG, or WebP image.'
                ) from error
            finally:
                upload.seek(0)
            if detected_format != allowed_formats[extension]:
                raise forms.ValidationError(
                    f'{upload.name} does not match its file extension.'
                )
        return None

    def clean_remove_photo_ids(self):
        raw_ids = self.cleaned_data['remove_photo_ids'].strip()
        if not raw_ids:
            return []

        values = [value.strip() for value in raw_ids.split(',')]
        if any(not value.isdigit() for value in values):
            raise forms.ValidationError('The selected photos are invalid.')

        photo_ids = [int(value) for value in values]
        if any(photo_id <= 0 or photo_id > 9223372036854775807 for photo_id in photo_ids):
            raise forms.ValidationError('The selected photos are invalid.')
        return list(dict.fromkeys(photo_ids))

    def clean(self):
        cleaned_data = super().clean()
        existing_count = 0
        if self.instance and self.instance.pk:
            existing_count = self.instance.photos.count()
            removed_ids = cleaned_data.get('remove_photo_ids', [])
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
