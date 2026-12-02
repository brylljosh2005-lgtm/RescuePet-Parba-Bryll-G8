from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.core.validators import MaxLengthValidator, MinLengthValidator
from django.db import models
from django.db.models import Q


class UserManager(BaseUserManager):
    def create_user(self, email, full_name, password=None, **extra_fields):
        if not email:
            raise ValueError('Email address is required.')
        if not full_name:
            raise ValueError('Full name is required.')

        email = self.normalize_email(email)
        user = self.model(email=email, full_name=full_name, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, full_name, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('role', User.Role.COMMUNITY)
        return self.create_user(email, full_name, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    class Role(models.TextChoices):
        COMMUNITY = 'community', 'Community Member'
        RESCUER = 'rescuer', 'Rescuer'

    email = models.EmailField(unique=True)
    full_name = models.CharField(
        max_length=150,
        validators=[MinLengthValidator(2)],
    )
    contact_number = models.CharField(max_length=30, blank=True)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.COMMUNITY)
    date_created = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)

    objects = UserManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['full_name']

    def __str__(self):
        return self.full_name


class AnimalCategory(models.Model):
    name = models.CharField(
        max_length=30,
        unique=True,
        validators=[MinLengthValidator(2)],
    )

    class Meta:
        ordering = ('name',)
        verbose_name_plural = 'animal categories'

    def __str__(self):
        return self.name


class Barangay(models.Model):
    name = models.CharField(
        max_length=80,
        unique=True,
        validators=[MinLengthValidator(2)],
    )

    class Meta:
        ordering = ('name',)
        verbose_name_plural = 'barangays'

    def __str__(self):
        return self.name


class CaseStatus(models.Model):
    name = models.CharField(max_length=20, unique=True)
    sequence_no = models.PositiveSmallIntegerField(unique=True)

    class Meta:
        ordering = ('sequence_no',)
        verbose_name_plural = 'case statuses'

    def __str__(self):
        return self.name


class AnimalReport(models.Model):
    class Condition(models.TextChoices):
        STRAY = 'Stray', 'Stray'
        ABANDONED = 'Abandoned', 'Abandoned'
        LOST = 'Lost', 'Lost'
        INJURED = 'Injured', 'Injured'

    reporter = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='animal_reports',
    )
    category = models.ForeignKey(
        AnimalCategory,
        on_delete=models.PROTECT,
        related_name='animal_reports',
    )
    barangay = models.ForeignKey(
        Barangay,
        on_delete=models.PROTECT,
        related_name='animal_reports',
    )
    breed = models.CharField(
        max_length=50,
        blank=True,
        validators=[MinLengthValidator(2)],
    )
    animal_condition = models.CharField(
        max_length=20,
        choices=Condition.choices,
    )
    description = models.TextField(
        validators=[
            MinLengthValidator(10),
            MaxLengthValidator(2000),
        ],
    )
    location_detail = models.CharField(
        max_length=200,
        validators=[MinLengthValidator(5)],
    )
    reported_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-reported_at',)
        constraints = [
            models.CheckConstraint(
                condition=Q(animal_condition__in=[
                    'Stray', 'Abandoned', 'Lost', 'Injured',
                ]),
                name='animal_report_valid_condition',
            ),
        ]

    def __str__(self):
        return f'Report #{self.pk} - {self.category}'


class ReportPhoto(models.Model):
    report = models.ForeignKey(
        AnimalReport,
        on_delete=models.CASCADE,
        related_name='photos',
    )
    image = models.ImageField(upload_to='animal_reports/%Y/%m/')
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('uploaded_at',)

    def __str__(self):
        return f'Photo #{self.pk} for Report #{self.report_id}'


class RescueCase(models.Model):
    report = models.OneToOneField(
        AnimalReport,
        on_delete=models.CASCADE,
        related_name='rescue_case',
    )
    status = models.ForeignKey(
        CaseStatus,
        on_delete=models.PROTECT,
        related_name='rescue_cases',
    )
    handler = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        related_name='handled_rescue_cases',
        null=True,
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
