from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import redirect, render
from django.shortcuts import get_object_or_404

from .forms import AnimalReportForm, ProfileForm, RegistrationForm
from .models import AnimalReport, CaseStatus, RescueCase, ReportPhoto, User


def register(request):
    if request.user.is_authenticated:
        return redirect('dashboard_redirect')
    if request.method == 'POST':
        form = RegistrationForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Your account has been created. Please log in.')
            return redirect('login')
    else:
        form = RegistrationForm()
    return render(request, 'accounts/register.html', {'form': form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect('home')
    if request.method == 'POST':
        email = request.POST.get('email', '').strip().lower()
        password = request.POST.get('password', '')
        user = authenticate(request, username=email, password=password)
        if user is not None:
            login(request, user)
            return redirect('dashboard_redirect')
        messages.error(request, 'Incorrect email address or password.')
    return render(request, 'accounts/login.html')


@login_required
def logout_view(request):
    if request.method == 'POST':
        logout(request)
    return redirect('home')


@login_required
def dashboard_redirect(request):
    if request.user.role == User.Role.RESCUER:
        return redirect('rescuer_dashboard')
    return redirect('community_dashboard')


@login_required
def community_dashboard(request):
    if request.user.role != User.Role.COMMUNITY:
        return redirect('rescuer_dashboard')
    return render(request, 'accounts/community_dashboard.html')


@login_required
def rescuer_dashboard(request):
    if request.user.role != User.Role.RESCUER:
        return redirect('community_dashboard')
    return render(request, 'accounts/rescuer_dashboard.html')


@login_required
def profile(request):
    if request.method == 'POST':
        form = ProfileForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Your profile has been updated.')
            return redirect('profile')
    else:
        form = ProfileForm(instance=request.user)
    return render(request, 'accounts/profile.html', {'form': form})


def community_member_required(view_func):
    def wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('login')
        if request.user.role != User.Role.COMMUNITY:
            messages.error(request, 'Only Community Members can manage animal reports.')
            return redirect('rescuer_dashboard')
        return view_func(request, *args, **kwargs)
    return wrapped


@login_required
@community_member_required
def report_list(request):
    reports = AnimalReport.objects.filter(
        reporter=request.user
    ).select_related(
        'category',
        'barangay',
        'rescue_case__status',
    ).prefetch_related('photos')
    return render(request, 'accounts/reports/list.html', {'reports': reports})


@login_required
@community_member_required
def report_create(request):
    uploaded_files = request.FILES.getlist('photos') if request.method == 'POST' else []
    if request.method == 'POST':
        form = AnimalReportForm(
            request.POST,
            uploaded_files=uploaded_files,
        )
        if form.is_valid():
            try:
                with transaction.atomic():
                    report = form.save(commit=False)
                    report.reporter = request.user
                    report.save()
                    reported_status = CaseStatus.objects.select_for_update().get(
                        name='Reported'
                    )
                    RescueCase.objects.create(
                        report=report,
                        status=reported_status,
                    )
                    for upload in uploaded_files:
                        ReportPhoto.objects.create(
                            report=report,
                            image=upload,
                        )
            except CaseStatus.DoesNotExist:
                form.add_error(None, 'The Reported case status is not configured.')
            else:
                messages.success(request, 'Your animal report has been submitted.')
                return redirect('report_detail', pk=report.pk)
    else:
        form = AnimalReportForm()
    return render(request, 'accounts/reports/form.html', {
        'form': form,
        'is_edit': False,
    })


@login_required
@community_member_required
def report_detail(request, pk):
    report = get_object_or_404(
        AnimalReport.objects.select_related(
            'category',
            'barangay',
            'rescue_case__status',
        ).prefetch_related('photos'),
        pk=pk,
        reporter=request.user,
    )
    return render(request, 'accounts/reports/detail.html', {'report': report})


def report_is_editable(report):
    return report.rescue_case.status.name == 'Reported'


@login_required
@community_member_required
def report_edit(request, pk):
    report = get_object_or_404(
        AnimalReport.objects.select_related('rescue_case__status'),
        pk=pk,
        reporter=request.user,
    )
    if not report_is_editable(report):
        messages.error(request, 'This report can no longer be edited.')
        return redirect('report_detail', pk=report.pk)

    uploaded_files = request.FILES.getlist('photos') if request.method == 'POST' else []
    if request.method == 'POST':
        form = AnimalReportForm(
            request.POST,
            instance=report,
            uploaded_files=uploaded_files,
        )
        if form.is_valid():
            with transaction.atomic():
                locked_report = AnimalReport.objects.select_for_update(of=('self',)).select_related(
                    'rescue_case__status'
                ).get(pk=report.pk)
                if not report_is_editable(locked_report):
                    messages.error(request, 'This report can no longer be edited.')
                    return redirect('report_detail', pk=locked_report.pk)

                updated_report = form.save()
                removed_ids = [
                    value
                    for value in form.cleaned_data['remove_photo_ids'].split(',')
                    if value
                ]
                if removed_ids:
                    removed_photos = updated_report.photos.filter(pk__in=removed_ids)
                    for photo in removed_photos:
                        photo.image.delete(save=False)
                    removed_photos.delete()
                for upload in uploaded_files:
                    ReportPhoto.objects.create(
                        report=updated_report,
                        image=upload,
                    )
            messages.success(request, 'Your animal report has been updated.')
            return redirect('report_detail', pk=updated_report.pk)
    else:
        form = AnimalReportForm(instance=report)
    return render(request, 'accounts/reports/form.html', {
        'form': form,
        'is_edit': True,
        'report': report,
    })


@login_required
@community_member_required
def report_cancel(request, pk):
    report = get_object_or_404(
        AnimalReport.objects.select_related('rescue_case__status'),
        pk=pk,
        reporter=request.user,
    )
    if not report_is_editable(report):
        messages.error(request, 'This report can no longer be cancelled.')
        return redirect('report_detail', pk=report.pk)
    if request.method == 'POST':
        with transaction.atomic():
            locked_report = AnimalReport.objects.select_for_update(of=('self',)).select_related(
                'rescue_case__status'
            ).get(pk=report.pk)
            if not report_is_editable(locked_report):
                messages.error(request, 'This report can no longer be cancelled.')
                return redirect('report_detail', pk=locked_report.pk)
            for photo in locked_report.photos.all():
                photo.image.delete(save=False)
            locked_report.delete()
        messages.success(request, 'Your animal report has been cancelled.')
        return redirect('report_list')
    return render(request, 'accounts/reports/cancel.html', {'report': report})