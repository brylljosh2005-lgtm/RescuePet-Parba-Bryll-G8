from django.db import migrations


def seed_lookup_data(apps, schema_editor):
    AnimalCategory = apps.get_model('accounts', 'AnimalCategory')
    Barangay = apps.get_model('accounts', 'Barangay')
    CaseStatus = apps.get_model('accounts', 'CaseStatus')

    for name in ('Dog', 'Cat', 'Other'):
        AnimalCategory.objects.get_or_create(name=name)

    for name in (
        'Barangay Placeholder 1',
        'Barangay Placeholder 2',
        'Barangay Placeholder 3',
    ):
        Barangay.objects.get_or_create(name=name)

    for sequence_no, name in enumerate(
        ('Reported', 'Rescued', 'Fostered', 'Adopted'),
        start=1,
    ):
        CaseStatus.objects.update_or_create(
            sequence_no=sequence_no,
            defaults={'name': name},
        )


def remove_lookup_data(apps, schema_editor):
    AnimalCategory = apps.get_model('accounts', 'AnimalCategory')
    Barangay = apps.get_model('accounts', 'Barangay')
    CaseStatus = apps.get_model('accounts', 'CaseStatus')

    AnimalCategory.objects.filter(
        name__in=('Dog', 'Cat', 'Other')
    ).delete()
    Barangay.objects.filter(
        name__startswith='Barangay Placeholder '
    ).delete()
    CaseStatus.objects.filter(
        name__in=('Reported', 'Rescued', 'Fostered', 'Adopted')
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0002_animalcategory_barangay_casestatus_animalreport_and_more'),
    ]

    operations = [
        migrations.RunPython(seed_lookup_data, remove_lookup_data),
    ]
